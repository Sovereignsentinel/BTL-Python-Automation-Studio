"""Clean CSV and Excel files with explicit, auditable data-loss controls."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
SUPPORTED_INPUTS = {".csv", ".xlsx", ".xls"}
SUPPORTED_OUTPUTS = {".csv", ".xlsx"}


def normalize_column_name(value: Any) -> str:
    text = re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower())
    return text.strip("_") or "unnamed_column"


def unique_column_names(values: list[Any]) -> list[str]:
    used: set[str] = set()
    result: list[str] = []
    for value in values:
        base = normalize_column_name(value)
        candidate, number = base, 2
        while candidate in used:
            candidate = f"{base}_{number}"
            number += 1
        used.add(candidate)
        result.append(candidate)
    return result


def clean_dataframe(
    dataframe: pd.DataFrame,
    validate_email: bool = False,
    email_column: str | None = None,
    deduplicate: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Return cleaned rows, rejected rows, and reconciliation counts.

    Duplicate removal is opt-in. Original source files are never modified.
    """
    rows_read = len(dataframe)
    frame = dataframe.copy(deep=True)
    frame.columns = unique_column_names(list(frame.columns))
    for column in frame.columns:
        if pd.api.types.is_object_dtype(frame[column]) or pd.api.types.is_string_dtype(frame[column]):
            frame[column] = frame[column].map(
                lambda value: value.strip() if isinstance(value, str) else value
            ).replace("", pd.NA)

    duplicates_removed = 0
    if deduplicate:
        duplicates_removed = int(frame.duplicated().sum())
        frame = frame.drop_duplicates().reset_index(drop=True)

    rejected = frame.iloc[0:0].copy()
    invalid_emails = 0
    if validate_email:
        selected = normalize_column_name(email_column) if email_column else None
        if selected is None:
            selected = next((name for name in ("email", "email_address") if name in frame.columns), None)
        if selected not in frame.columns:
            detected = ", ".join(repr(name) for name in frame.columns) or "(no columns detected)"
            requested = repr(selected) if selected else "(automatic detection)"
            raise ValueError(
                "Email validation could not match a column. "
                f"Requested email column: {requested}. "
                f"Detected source columns: {detected}. "
                "Check the uploaded file's header row and the Email column setting."
            )
        values = frame[selected].fillna("").astype(str)
        valid_mask = values.map(lambda value: bool(EMAIL_PATTERN.fullmatch(value)))
        rejected = frame.loc[~valid_mask].copy()
        invalid_emails = len(rejected)
        frame = frame.loc[valid_mask].copy().reset_index(drop=True)

    stats = {
        "rows_read": rows_read,
        "duplicates_removed": duplicates_removed,
        "invalid_emails": invalid_emails,
        "rows_written": len(frame),
        "rows_rejected": len(rejected),
        "rows_accounted_for": len(frame) + len(rejected) + duplicates_removed,
    }
    if stats["rows_accounted_for"] != rows_read:
        raise RuntimeError("Row reconciliation failed; outputs were not written.")
    return frame, rejected, stats


def read_input(path: Path) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path, dtype=object, keep_default_na=False)
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path, dtype=object, keep_default_na=False)
    raise ValueError("Unsupported input format. Use .csv, .xlsx, or .xls.")


def _safe_cell(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    # Neutralize spreadsheet formula execution in both XLSX and CSV exports.
    probe = value.lstrip(" \\t\\r\\n")
    if probe.startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def write_output(frame: pd.DataFrame, path: Path, overwrite: bool = False) -> None:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_OUTPUTS:
        raise ValueError("Output format must be .csv or .xlsx.")
    if path.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite existing file: {path}. Use --overwrite.")
    path.parent.mkdir(parents=True, exist_ok=True)
    safe = frame.copy(deep=True).map(_safe_cell)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=suffix, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        if suffix == ".csv":
            safe.to_csv(temporary, index=False, encoding="utf-8-sig")
        else:
            safe.to_excel(temporary, index=False, engine="openpyxl")
        temporary.replace(path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Clean CSV/XLS/XLSX files with row reconciliation and safe exports.",
        epilog="Duplicate removal is opt-in. Source files are never changed. Formula-like text is escaped in exports.",
    )
    parser.add_argument("input", type=Path, help="Source .csv, .xlsx, or .xls file")
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    parser.add_argument("--validate-email", action="store_true", help="Write invalid/missing email rows to a rejected file")
    parser.add_argument("--email-column", help="Email column name (source spelling accepted)")
    parser.add_argument("--deduplicate", action="store_true", help="Remove exact duplicate rows (off by default)")
    parser.add_argument("--output-format", choices=("csv", "xlsx"), help="Output format; defaults to input format")
    parser.add_argument("--overwrite", action="store_true", help="Allow replacing existing output files")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    source_path = args.input
    if not source_path.exists() or not source_path.is_file():
        parser.error(f"Input file not found: {source_path}")
    if source_path.suffix.lower() not in SUPPORTED_INPUTS:
        parser.error("Unsupported input format. Use .csv, .xlsx, or .xls.")
    output_format = args.output_format or ("xlsx" if source_path.suffix.lower() in {".xls", ".xlsx"} else "csv")
    suffix = f".{output_format}"
    try:
        source = read_input(source_path)
        cleaned, rejected, stats = clean_dataframe(
            source, args.validate_email, args.email_column, args.deduplicate
        )
        args.output_dir.mkdir(parents=True, exist_ok=True)
        cleaned_path = args.output_dir / f"{source_path.stem}_cleaned{suffix}"
        rejected_path = args.output_dir / f"{source_path.stem}_rejected{suffix}" if args.validate_email else None
        summary_path = args.output_dir / f"{source_path.stem}_summary.json"
        if summary_path.exists() and not args.overwrite:
            raise FileExistsError(f"Refusing to overwrite existing file: {summary_path}. Use --overwrite.")
        write_output(cleaned, cleaned_path, args.overwrite)
        if rejected_path:
            write_output(rejected, rejected_path, args.overwrite)
        summary = {
            **stats, "input_file": source_path.name, "cleaned_file": cleaned_path.name,
            "rejected_file": rejected_path.name if rejected_path else None,
            "output_format": output_format, "deduplication_enabled": args.deduplicate,
        }
        temporary = summary_path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        temporary.replace(summary_path)
    except (ValueError, OSError, pd.errors.ParserError, pd.errors.EmptyDataError, ImportError) as error:
        parser.exit(1, f"Cleaning failed: {error}\\n")
    print(json.dumps({**summary, "summary_file": summary_path.name}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

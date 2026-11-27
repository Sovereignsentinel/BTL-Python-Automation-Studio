"""Clean CSV and Excel files with repeatable, auditable outputs."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
SUPPORTED_INPUTS = {".csv", ".xlsx", ".xls"}
SUPPORTED_OUTPUTS = {".csv", ".xlsx"}


def normalize_column_name(value: Any) -> str:
    """Convert a column label to lowercase snake_case."""
    text = re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower())
    return text.strip("_") or "unnamed_column"


def unique_column_names(values: list[Any]) -> list[str]:
    """Normalize labels and add stable suffixes when names collide."""
    counts: dict[str, int] = {}
    result: list[str] = []
    for value in values:
        base = normalize_column_name(value)
        counts[base] = counts.get(base, 0) + 1
        result.append(base if counts[base] == 1 else f"{base}_{counts[base]}")
    return result


def clean_dataframe(
    dataframe: pd.DataFrame, validate_email: bool = False, email_column: str | None = None
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Normalize columns and text, remove duplicates, and optionally validate email."""
    rows_read = len(dataframe)
    frame = dataframe.copy()
    frame.columns = unique_column_names(list(frame.columns))

    for column in frame.columns:
        if pd.api.types.is_object_dtype(frame[column]) or pd.api.types.is_string_dtype(frame[column]):
            frame[column] = frame[column].map(
                lambda value: value.strip() if isinstance(value, str) else value
            ).replace("", pd.NA)

    duplicates_removed = int(frame.duplicated().sum())
    frame = frame.drop_duplicates().reset_index(drop=True)
    rejected = frame.iloc[0:0].copy()
    invalid_emails = 0

    if validate_email:
        candidates = [email_column] if email_column else ["email", "email_address"]
        selected = next((name for name in candidates if name in frame.columns), None)
        if selected is None:
            raise ValueError(
                "Email validation requested, but no email/email_address column was found. "
                "Use --email-column to specify the column."
            )
        if selected not in frame.columns:
            raise ValueError(f"Email column {selected!r} was not found after column normalization.")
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
    }
    return frame, rejected, stats


def read_input(path: Path) -> pd.DataFrame:
    """Read a supported CSV or Excel file."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path)
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    raise ValueError("Unsupported input format. Use .csv, .xlsx, or .xls.")


def write_output(frame: pd.DataFrame, path: Path) -> None:
    """Write a dataframe as CSV or XLSX."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        frame.to_csv(path, index=False)
    elif suffix == ".xlsx":
        frame.to_excel(path, index=False)
    else:
        raise ValueError("Output format must be .csv or .xlsx.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Clean CSV/Excel files: normalize columns, trim text, deduplicate, and validate."
    )
    parser.add_argument("input", type=Path, help="Input .csv, .xlsx, or .xls file")
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    parser.add_argument("--validate-email", action="store_true",
                        help="Separate rows with missing or invalid email addresses")
    parser.add_argument("--email-column", help="Email column name (after snake_case normalization)")
    parser.add_argument("--output-format", choices=("csv", "xlsx"),
                        help="Output format; defaults to the input format (XLS becomes XLSX)")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    input_path: Path = args.input
    if not input_path.exists() or not input_path.is_file():
        raise SystemExit(f"Input file not found: {input_path}")
    if input_path.suffix.lower() not in SUPPORTED_INPUTS:
        raise SystemExit("Unsupported input format. Use .csv, .xlsx, or .xls.")

    output_format = args.output_format or (
        "xlsx" if input_path.suffix.lower() in {".xlsx", ".xls"} else "csv"
    )
    suffix = f".{output_format}"
    try:
        source = read_input(input_path)
        cleaned, rejected, stats = clean_dataframe(
            source, validate_email=args.validate_email, email_column=args.email_column
        )
        args.output_dir.mkdir(parents=True, exist_ok=True)
        cleaned_path = args.output_dir / f"{input_path.stem}_cleaned{suffix}"
        write_output(cleaned, cleaned_path)
        rejected_path = None
        if args.validate_email:
            rejected_path = args.output_dir / f"{input_path.stem}_rejected{suffix}"
            write_output(rejected, rejected_path)
        summary_path = args.output_dir / f"{input_path.stem}_summary.json"
        summary = {
            **stats,
            "input_file": str(input_path),
            "cleaned_file": str(cleaned_path),
            "rejected_file": str(rejected_path) if rejected_path else None,
            "output_format": output_format,
        }
        summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    except (ValueError, OSError, pd.errors.ParserError, pd.errors.EmptyDataError) as error:
        raise SystemExit(str(error)) from error

    print(json.dumps({**summary, "summary_file": str(summary_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Clean CSV and Excel files with an auditable command-line interface."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def normalize_column_name(value: Any) -> str:
    """Convert a column label to lowercase snake_case."""
    text = str(value).strip().lower()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_") or "unnamed_column"


def clean_dataframe(
    dataframe: pd.DataFrame, validate_email: bool = False
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Normalize columns and values, remove duplicates, and optionally validate email."""
    rows_read = len(dataframe)
    frame = dataframe.copy()
    frame.columns = [normalize_column_name(column) for column in frame.columns]

    for column in frame.columns:
        if pd.api.types.is_object_dtype(frame[column]) or pd.api.types.is_string_dtype(frame[column]):
            frame[column] = frame[column].map(
                lambda value: value.strip() if isinstance(value, str) else value
            )
            frame[column] = frame[column].replace("", pd.NA)

    duplicates_removed = int(frame.duplicated().sum())
    frame = frame.drop_duplicates().reset_index(drop=True)

    rejected = pd.DataFrame(columns=frame.columns)
    invalid_emails = 0
    email_column = next((name for name in ("email", "email_address") if name in frame.columns), None)
    if validate_email and email_column:
        email_values = frame[email_column].fillna("").astype(str)
        valid_mask = email_values.map(lambda value: bool(EMAIL_PATTERN.fullmatch(value)))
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
    """Write a dataframe using the output file extension."""
    if path.suffix.lower() == ".csv":
        frame.to_csv(path, index=False)
    elif path.suffix.lower() == ".xlsx":
        frame.to_excel(path, index=False)
    else:
        raise ValueError("Output format must be .csv or .xlsx.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Clean CSV/Excel files: normalize columns, trim text, and remove duplicates."
    )
    parser.add_argument("input", type=Path, help="Input .csv, .xlsx, or .xls file")
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    parser.add_argument(
        "--validate-email", action="store_true",
        help="Separate rows with missing or invalid email addresses",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    input_path: Path = args.input
    if not input_path.exists() or not input_path.is_file():
        raise SystemExit(f"Input file not found: {input_path}")

    try:
        source = read_input(input_path)
        cleaned, rejected, stats = clean_dataframe(source, args.validate_email)
    except (ValueError, OSError, pd.errors.ParserError) as error:
        raise SystemExit(str(error)) from error

    args.output_dir.mkdir(parents=True, exist_ok=True)
    output_suffix = ".xlsx" if input_path.suffix.lower() in {".xlsx", ".xls"} else ".csv"
    stem = input_path.stem
    cleaned_path = args.output_dir / f"{stem}_cleaned{output_suffix}"
    write_output(cleaned, cleaned_path)

    if args.validate_email:
        write_output(rejected, args.output_dir / f"{stem}_rejected{output_suffix}")

    summary_path = args.output_dir / f"{stem}_summary.json"
    summary_path.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps({"cleaned_file": str(cleaned_path), "summary_file": str(summary_path), **stats}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

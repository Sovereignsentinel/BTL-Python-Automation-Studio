import importlib.util
from pathlib import Path

import pandas as pd

MODULE_PATH = Path(__file__).parents[1] / "01-data-cleaner" / "cleaner.py"
SPEC = importlib.util.spec_from_file_location("cleaner", MODULE_PATH)
cleaner = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(cleaner)


def test_normalizes_columns_and_trims_text():
    source = pd.DataFrame({"Full Name": [" Ada Lovelace "], "Email": [" ada@example.com "]})
    cleaned, rejected, stats = cleaner.clean_dataframe(source, validate_email=True)
    assert list(cleaned.columns) == ["full_name", "email"]
    assert cleaned.iloc[0]["full_name"] == "Ada Lovelace"
    assert rejected.empty
    assert stats["rows_written"] == 1


def test_removes_duplicates():
    source = pd.DataFrame({"Name": ["Ada", "Ada"], "City": ["London", "London"]})
    cleaned, _, stats = cleaner.clean_dataframe(source)
    assert len(cleaned) == 1
    assert stats["duplicates_removed"] == 1


def test_rejects_invalid_and_missing_emails():
    source = pd.DataFrame({"Email": ["valid@example.com", "not-an-email", None]})
    cleaned, rejected, stats = cleaner.clean_dataframe(source, validate_email=True)
    assert len(cleaned) == 1
    assert len(rejected) == 2
    assert stats["invalid_emails"] == 2

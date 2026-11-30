import importlib.util
from pathlib import Path

import pandas as pd
import pytest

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
    assert stats["rows_accounted_for"] == stats["rows_read"]


def test_duplicates_are_preserved_by_default():
    source = pd.DataFrame({"Name": ["Ada", "Ada"], "City": ["London", "London"]})
    cleaned, _, stats = cleaner.clean_dataframe(source)
    assert len(cleaned) == 2
    assert stats["duplicates_removed"] == 0


def test_deduplication_is_explicit_and_reconciled():
    source = pd.DataFrame({"Name": ["Ada", "Ada"], "City": ["London", "London"]})
    cleaned, _, stats = cleaner.clean_dataframe(source, deduplicate=True)
    assert len(cleaned) == 1
    assert stats["duplicates_removed"] == 1
    assert stats["rows_accounted_for"] == 2


def test_rejects_invalid_and_missing_emails():
    source = pd.DataFrame({"Email": ["valid@example.com", "not-an-email", None]})
    cleaned, rejected, stats = cleaner.clean_dataframe(source, validate_email=True)
    assert len(cleaned) == 1
    assert len(rejected) == 2
    assert stats["invalid_emails"] == 2


def test_disambiguates_duplicate_normalized_column_names():
    source = pd.DataFrame(
        [["first", "second", "third"]],
        columns=["Full Name", "full-name", "full_name_2"],
    )
    cleaned, _, _ = cleaner.clean_dataframe(source)
    assert list(cleaned.columns) == ["full_name", "full_name_2", "full_name_2_2"]


def test_email_validation_requires_a_matching_column():
    with pytest.raises(ValueError, match="could not match a column"):
        cleaner.clean_dataframe(
            pd.DataFrame({"Name": ["Ada"]}),
            validate_email=True,
        )


def test_supports_explicit_email_column():
    source = pd.DataFrame({"Contact Email": ["ada@example.com", "bad"]})
    cleaned, rejected, _ = cleaner.clean_dataframe(
        source,
        validate_email=True,
        email_column="Contact Email",
    )
    assert len(cleaned) == 1
    assert len(rejected) == 1


@pytest.mark.parametrize(
    "email",
    ["ada@example.com", "grace.hopper@navy.mil"],
)
def test_accepts_valid_email_formats(email):
    assert cleaner.EMAIL_PATTERN.fullmatch(email)


@pytest.mark.parametrize(
    "email",
    ["ada@exampleXcom", "ada@@example.com", "ada @example.com"],
)
def test_rejects_malformed_email_formats(email):
    assert cleaner.EMAIL_PATTERN.fullmatch(email) is None


def test_formula_like_values_are_escaped():
    assert cleaner._safe_cell("=1+1") == "'=1+1"
    assert cleaner._safe_cell("  @SUM(A1:A2)") == "'  @SUM(A1:A2)"
    assert cleaner._safe_cell("ordinary text") == "ordinary text"


def test_export_refuses_overwrite_unless_requested(tmp_path):
    output = tmp_path / "existing.csv"
    output.write_text("old", encoding="utf-8")

    with pytest.raises(FileExistsError):
        cleaner.write_output(pd.DataFrame({"a": [1]}), output)

    cleaner.write_output(pd.DataFrame({"a": [1]}), output, overwrite=True)
    assert output.read_text(encoding="utf-8-sig").splitlines() == ["a", "1"]


def test_original_dataframe_is_not_mutated():
    source = pd.DataFrame({"Name": [" Ada "]})
    before = source.copy(deep=True)

    cleaner.clean_dataframe(source)

    pd.testing.assert_frame_equal(source, before)



def test_expected_five_row_email_validation_rejects_both_malformed_addresses():
    source = pd.DataFrame(
        {
            "name": ["Ada", "Grace", "Edsger", "Alan", "Katherine"],
            "email": [
                "ada@example.com",
                "grace.hopper@example.org",
                "edsger@example.net",
                "alan.example.com",
                "katherine@@example.com",
            ],
        }
    )
    cleaned, rejected, stats = cleaner.clean_dataframe(
        source, validate_email=True, email_column="email"
    )
    assert cleaned["name"].tolist() == ["Ada", "Grace", "Edsger"]
    assert rejected["name"].tolist() == ["Alan", "Katherine"]
    assert stats == {
        "rows_read": 5,
        "duplicates_removed": 0,
        "invalid_emails": 2,
        "rows_written": 3,
        "rows_rejected": 2,
        "rows_accounted_for": 5,
    }

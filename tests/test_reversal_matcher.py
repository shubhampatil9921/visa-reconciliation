
from pathlib import Path

import pandas as pd
import pytest

from app.reconciliation.reversal_matcher import (
    match_reversal_events,
)


BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    BASE_DIR / "data" / "output" / "normalized_events.csv"
)


@pytest.fixture
def normalized_events():
    return pd.read_csv(INPUT_FILE, dtype=str)


def test_partial_reversal(normalized_events):
    results = match_reversal_events(normalized_events)

    result = results[
        results["original_ref"] == "REF0005"
    ].iloc[0]

    assert result["original_amount"] == "900"
    assert result["cbs_reversal_amount"] == "300"
    assert result["cms_reversal_amount"] == "300"
    assert result["visa_reversal_amount"] == "300"

    assert result["source_match_status"] == "MATCHED"
    assert result["reversal_status"] == "PARTIALLY_REVERSED"


def test_full_reversal(normalized_events):
    results = match_reversal_events(normalized_events)

    result = results[
        results["original_ref"] == "REF0006"
    ].iloc[0]

    assert result["original_amount"] == "750"
    assert result["cbs_reversal_amount"] == "750"
    assert pd.isna(result["cms_reversal_amount"])
    assert result["visa_reversal_amount"] == "750"

    assert result["source_match_status"] == "UNMATCHED"
    assert result["reversal_status"] == "REVERSED"


def test_reversal_without_original(normalized_events):
    results = match_reversal_events(normalized_events)

    result = results[
        results["original_ref"] == "REF0008"
    ].iloc[0]

    assert pd.isna(result["original_amount"])
    assert pd.isna(result["cbs_reversal_amount"])
    assert pd.isna(result["cms_reversal_amount"])
    assert result["visa_reversal_amount"] == "350"

    assert result["source_match_status"] == "UNMATCHED"
    assert result["reversal_status"] == "NEEDS_REVIEW"


def test_missing_source_amount_is_not_zero(normalized_events):
    results = match_reversal_events(normalized_events)

    result = results[
        results["original_ref"] == "REF0006"
    ].iloc[0]

    assert pd.isna(result["cms_reversal_amount"])


def test_three_reversal_groups_are_processed(normalized_events):
    results = match_reversal_events(normalized_events)

    assert len(results) == 3

    assert set(results["original_ref"]) == {
        "REF0005",
        "REF0006",
        "REF0008",
    }


def test_missing_required_column_raises_error(normalized_events):
    invalid_events = normalized_events.drop(
        columns=["original_ref"]
    )

    with pytest.raises(ValueError, match="Missing required columns"):
        match_reversal_events(invalid_events)

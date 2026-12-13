
import pandas as pd

from app.ingestion.validators import validate_source


def make_cbs_record(**overrides):
    """Create a valid CBS record for testing."""
    record = {
        "transaction_id": "C001",
        "transaction_date": "2026-10-05",
        "posting_date": "2026-10-05",
        "account_ref": "ACCT001",
        "pan_token": "TOKEN0001",
        "auth_code": "A00001",
        "txn_type": "PURCHASE",
        "debit_credit": "D",
        "amount": "-1000",
        "currency": "INR",
        "reference_id": "REF0001",
    }

    record.update(overrides)
    return record


def test_valid_cbs_record_is_accepted():
    df = pd.DataFrame([make_cbs_record()])

    valid, rejected, errors = validate_source("CBS", df)

    assert len(valid) == 1
    assert len(rejected) == 0
    assert errors.empty


def test_negative_cbs_amount_is_accepted():
    df = pd.DataFrame([
        make_cbs_record(amount="-1000")
    ])

    valid, rejected, errors = validate_source("CBS", df)

    assert len(valid) == 1
    assert len(rejected) == 0


def test_invalid_amount_is_rejected():
    df = pd.DataFrame([
        make_cbs_record(amount="invalid")
    ])

    valid, rejected, errors = validate_source("CBS", df)

    assert len(valid) == 0
    assert len(rejected) == 1
    assert "INVALID_AMOUNT" in errors["error_code"].values


def test_invalid_date_is_rejected():
    df = pd.DataFrame([
        make_cbs_record(transaction_date="2026-15-40")
    ])

    valid, rejected, errors = validate_source("CBS", df)

    assert len(valid) == 0
    assert len(rejected) == 1
    assert "INVALID_DATE" in errors["error_code"].values


def test_duplicate_source_ids_are_rejected():
    df = pd.DataFrame([
        make_cbs_record(transaction_id="C001"),
        make_cbs_record(transaction_id="C001", amount="-2000"),
    ])

    valid, rejected, errors = validate_source("CBS", df)

    assert len(valid) == 0
    assert len(rejected) == 2
    assert "DUPLICATE_SOURCE_ID" in errors["error_code"].values

def test_duplicate_source_ids_are_rejected_within_batch():
    df = pd.DataFrame([
        make_cbs_record(transaction_id="C001"),
        make_cbs_record(transaction_id="C001", amount="-3000"),
    ])
    valid, rejected, errors = validate_source("CBS", df)
    assert len(valid) == 0
    assert len(rejected) == 2
    assert "DUPLICATE_SOURCE_ID" in errors["error_code"].values


def test_missing_required_column_is_detected():
    df = pd.DataFrame([
        make_cbs_record()
    ]).drop(columns=["pan_token"])

    valid, rejected, errors = validate_source("CBS", df)

    assert len(valid) == 0
    assert len(rejected) == 1
    assert "MISSING_COLUMN" in errors["error_code"].values

def test_valid_amount_entry():
    df = pd.DataFrame([make_cbs_record(amount="--200")])
    valid, rejected, errors = validate_source("CBS",df)

    assert len(rejected) == 1
    assert len(valid) == 0
    assert "INVALID_AMOUNT" in errors["error_code"].values


def test_valid_record_is_not_modified():
    df = pd.DataFrame([make_cbs_record()])
    original = df.copy(deep=True)

    validate_source("CBS", df)

    pd.testing.assert_frame_equal(df, original)
    
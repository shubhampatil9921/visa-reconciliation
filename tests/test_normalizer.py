
from decimal import Decimal

from app.reconciliation.normalizer import normalize_record


def test_cbs_negative_amount_becomes_positive_magnitude():
    row = {
        "transaction_id": "C001",
        "transaction_date": "2026-10-05",
        "reference_id": "REF0001",
        "txn_type": "PURCHASE",
        "amount": "-1000",
        "pan_token": "TOKEN0001",
        "auth_code": "A00001",
        "currency": "INR",
        "debit_credit": "D",
    }

    result = normalize_record("CBS", row)

    assert result["amount_magnitude"] == "1000"
    assert result["debit_credit"] == "D"
    assert result["event_group"] == "ORIGINAL"
    assert result["normalized_event_id"] == "CBS:C001"


def test_visa_reversal_is_classified_correctly():
    row = {
        "visa_id": "V005R",
        "clearing_date": "2026-10-07",
        "txn_date": "2026-10-06",
        "original_ref": "REF0005",
        "event_type": "REVERSAL",
        "amount": "300",
        "pan_token": "TOKEN0005",
        "auth_code": "A00005",
        "currency": "INR",
    }

    result = normalize_record("VISA", row)

    assert result["event_group"] == "REVERSAL"
    assert result["amount_magnitude"] == "300"
    assert result["event_date"] == "2026-10-07"
    assert result["transaction_date"] == "2026-10-06"


def test_cms_auth_is_classified_as_original():
    row = {
        "event_id": "MS001",
        "event_date": "2026-10-05",
        "original_ref": "REF0001",
        "txn_type": "AUTH",
        "amount": "1000",
        "pan_token": "TOKEN0001",
        "auth_code": "A00001",
        "currency": "INR",
    }

    result = normalize_record("CMS", row)

    assert result["event_group"] == "ORIGINAL"
    assert result["amount_magnitude"] == "1000"
    assert result["debit_credit"] is None


def test_ttum_is_classified_as_existing_adjustment():
    row = {
        "ttum_id": "TT012",
        "posting_date": "2026-10-10",
        "source_case_id": "S12",
        "debit_credit": "C",
        "amount": "600",
        "currency": "INR",
    }

    result = normalize_record("TTUM_CBS", row)

    assert result["event_group"] == "EXISTING_ADJUSTMENT"
    assert result["amount_magnitude"] == "600"
    assert result["debit_credit"] == "C"


def test_original_amount_is_not_modified():
    row = {
        "transaction_id": "C001",
        "transaction_date": "2026-10-05",
        "reference_id": "REF0001",
        "txn_type": "PURCHASE",
        "amount": "-1000",
        "pan_token": "TOKEN0001",
        "auth_code": "A00001",
        "currency": "INR",
        "debit_credit": "D",
    }

    original_amount = row["amount"]

    normalize_record("CBS", row)

    assert row["amount"] == original_amount

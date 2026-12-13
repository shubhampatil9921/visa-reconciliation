
import pandas as pd
import pytest

from app.reconciliation.tat_calculator import calculate_tat


def create_test_data(status, transaction_date):
    consolidated_cases = pd.DataFrame([
        {
            "case_id": "CASE-001",
            "business_key": "TOKEN001|AUTH001|INR",
            "status": status,
            "reason": "Test case",
        }
    ])

    lifecycle = pd.DataFrame([
        {
            "case_id": "CASE-001",
            "run_date": "2026-10-11",
            "transaction_date": transaction_date,
        }
    ])

    return consolidated_cases, lifecycle


def test_overdue_case():
    cases, lifecycle = create_test_data("OPEN", "2026-10-05")

    result = calculate_tat(cases, lifecycle)

    assert result.iloc[0]["age_days"] == 6
    assert result.iloc[0]["tat_status"] == "OVERDUE"


def test_due_today_case():
    cases, lifecycle = create_test_data("NEEDS_REVIEW", "2026-10-07")

    result = calculate_tat(cases, lifecycle)

    assert result.iloc[0]["age_days"] == 4
    assert result.iloc[0]["tat_status"] == "DUE_TODAY"


def test_within_tat_case():
    cases, lifecycle = create_test_data("EXCEPTION", "2026-10-08")

    result = calculate_tat(cases, lifecycle)

    assert result.iloc[0]["age_days"] == 3
    assert result.iloc[0]["tat_status"] == "WITHIN_TAT"


def test_resolved_case_not_applicable():
    cases, lifecycle = create_test_data("RECONCILED", "2026-10-05")

    result = calculate_tat(cases, lifecycle)

    assert result.iloc[0]["tat_status"] == "NOT_APPLICABLE"


def test_missing_transaction_date():
    cases, lifecycle = create_test_data("NEEDS_REVIEW", None)

    result = calculate_tat(cases, lifecycle)

    assert pd.isna(result.iloc[0]["age_days"])
    assert result.iloc[0]["tat_status"] == "NOT_CALCULATED"

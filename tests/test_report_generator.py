import pandas as pd

from app.reporting import report_generator


def test_open_exceptions_contains_only_unresolved_cases(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        report_generator, "OUTPUT_DIR", tmp_path
    )

    cases = pd.DataFrame({
        "case_id": ["C001", "C002", "C003", "C004"],
        "business_key": ["K001", "K002", "K003", "K004"],
        "status": [
            "RECONCILED",
            "OPEN",
            "NEEDS_REVIEW",
            "EXCEPTION",
        ],
        "original_match_status": [
            "MATCHED",
            "UNMATCHED",
            "NEEDS_REVIEW",
            "AMOUNT_MISMATCH",
        ],
        "cbs_amount": [1000, 500, 700, 1100],
        "cms_amount": [1000, 500, 700, 1100],
        "visa_amount": [1000, None, 700, 1000],
        "age_days": [0, 5, 4, 3],
        "tat_status": [
            "NOT_APPLICABLE",
            "OVERDUE",
            "DUE_TODAY",
            "WITHIN_TAT",
        ],
        "reason": [
            "All three sources have matching amounts.",
            "Missing records from: VISA",
            "Multiple original events found.",
            "CBS, CMS and VISA amounts do not match.",
        ],
    })

    result = report_generator.generate_open_exceptions(cases)

    assert len(result) == 3
    assert set(result["case_id"]) == {"C002", "C003", "C004"}
    assert set(result["category"]) == {
        "MISSING_SOURCE",
        "DUPLICATE_OR_AMBIGUOUS",
        "AMOUNT_MISMATCH",
    }

    mismatch = result[result["case_id"] == "C004"].iloc[0]
    assert mismatch["discrepancy_amount"] == 100

    assert "recommended_action" in result.columns
    assert "tat_status" in result.columns

    saved = pd.read_csv(tmp_path / "open_exceptions.csv")
    assert len(saved) == 3


def test_daily_summary_counts_each_status_correctly(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        report_generator, "OUTPUT_DIR", tmp_path
    )

    lifecycle = pd.DataFrame({
        "run_date": [
            "2026-10-05",
            "2026-10-05",
            "2026-10-05",
            "2026-10-06",
            "2026-10-06",
        ],
        "case_id": ["C001", "C002", "C003", "C001", "C004"],
        "case_status": [
            "Reconciled",
            "Open",
            "Open",
            "Reconciled",
            "Needs Review",
        ],
        "transaction_date": [
            "2026-10-05",
            "2026-10-05",
            "2026-10-05",
            "2026-10-05",
            "2026-10-02",
        ],
    })

    normalized_events = pd.DataFrame(columns=[
        "source",
        "event_date",
        "event_group",
        "amount_magnitude",
        "debit_credit",
    ])

    result = report_generator.generate_daily_summary(
        lifecycle, normalized_events
    )

    assert len(result) == 2

    first_day = result[result["run_date"] == "2026-10-05"].iloc[0]

    assert first_day["total_cases"] == 3
    assert first_day["reconciled_cases"] == 1
    assert first_day["open_cases"] == 2
    assert first_day["needs_review_cases"] == 0
    assert first_day["exception_cases"] == 0
    assert first_day["within_tat_cases"] == 2

    second_day = result[result["run_date"] == "2026-10-06"].iloc[0]

    assert second_day["total_cases"] == 2
    assert second_day["reconciled_cases"] == 1
    assert second_day["open_cases"] == 0
    assert second_day["needs_review_cases"] == 1
    assert second_day["due_today_cases"] == 1

    assert (tmp_path / "daily_summary.csv").exists()
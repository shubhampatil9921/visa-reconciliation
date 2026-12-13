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
        "status": [
            "RECONCILED",
            "OPEN",
            "NEEDS_REVIEW",
            "EXCEPTION",
        ],
    })

    result = report_generator.generate_open_exceptions(cases)

    assert len(result) == 3
    assert set(result["status"]) == {
        "OPEN",
        "NEEDS_REVIEW",
        "EXCEPTION",
    }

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
        "case_status": [
            "Reconciled",
            "Open",
            "Open",
            "Reconciled",
            "Needs Review",
        ],
    })

    result = report_generator.generate_daily_summary(lifecycle)

    assert len(result) == 2

    first_day = result[result["run_date"] == "2026-10-05"].iloc[0]

    assert first_day["total_cases"] == 3
    assert first_day["reconciled_cases"] == 1
    assert first_day["open_cases"] == 2
    assert first_day["needs_review_cases"] == 0
    assert first_day["exception_cases"] == 0

    second_day = result[result["run_date"] == "2026-10-06"].iloc[0]

    assert second_day["total_cases"] == 2
    assert second_day["reconciled_cases"] == 1
    assert second_day["open_cases"] == 0
    assert second_day["needs_review_cases"] == 1

    assert (tmp_path / "daily_summary.csv").exists()
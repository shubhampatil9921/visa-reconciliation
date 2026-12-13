
from pathlib import Path

import pandas as pd


OUTPUT_DIR = Path("data/output")


def generate_open_exceptions(cases):
    unresolved_statuses = {
        "OPEN",
        "NEEDS_REVIEW",
        "EXCEPTION",
    }

    exceptions = cases[
        cases["status"].astype(str).str.strip().str.upper().isin(
            unresolved_statuses
        )
    ].copy()

    output_path = OUTPUT_DIR / "open_exceptions.csv"
    exceptions.to_csv(output_path, index=False)

    print(f"Open exceptions generated: {len(exceptions)}")
    print(f"Saved to: {output_path}")

    return exceptions


def generate_daily_summary(lifecycle):
    status_mapping = {
        "RECONCILED": "reconciled_cases",
        "OPEN": "open_cases",
        "NEEDS REVIEW": "needs_review_cases",
        "NEEDS_REVIEW": "needs_review_cases",
        "EXCEPTION": "exception_cases",
    }

    lifecycle = lifecycle.copy()

    lifecycle["summary_status"] = (
        lifecycle["case_status"]
        .astype(str)
        .str.strip()
        .str.upper()
        .map(status_mapping)
    )

    summary = (
        lifecycle
        .groupby(["run_date", "summary_status"])
        .size()
        .unstack(fill_value=0)
    )

    expected_columns = [
        "reconciled_cases",
        "open_cases",
        "needs_review_cases",
        "exception_cases",
    ]

    for column in expected_columns:
        if column not in summary.columns:
            summary[column] = 0

    summary = summary[expected_columns]

    summary["total_cases"] = summary.sum(axis=1)

    summary = summary.reset_index()

    summary = summary[
        [
            "run_date",
            "total_cases",
            "reconciled_cases",
            "open_cases",
            "needs_review_cases",
            "exception_cases",
        ]
    ]

    summary = summary.sort_values("run_date")

    output_path = OUTPUT_DIR / "daily_summary.csv"
    summary.to_csv(output_path, index=False)

    print(f"Daily summary generated: {len(summary)} run dates")
    print(f"Saved to: {output_path}")

    return summary


def main():
    cases = pd.read_csv(
        OUTPUT_DIR / "reconciliation_cases.csv"
    )

    lifecycle = pd.read_csv(
        OUTPUT_DIR / "case_lifecycle.csv"
    )

    generate_open_exceptions(cases)
    generate_daily_summary(lifecycle)


if __name__ == "__main__":
    main()

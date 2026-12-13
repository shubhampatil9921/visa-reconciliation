
from pathlib import Path

import pandas as pd


OUTPUT_DIR = Path("data/output")

UNRESOLVED_STATUSES = {
    "OPEN",
    "EXCEPTION",
    "NEEDS_REVIEW",
}

RESOLVED_STATUSES = {
    "RECONCILED",
    "REVERSED",
    "PARTIALLY REVERSED",
}


def classify_exception(row):
    """Classify an unresolved case using its existing reason and status."""

    reason = str(row.get("reason", "")).lower()
    status = str(row.get("status", "")).upper()
    original_status = str(
        row.get("original_match_status", "")
    ).upper()

    if original_status == "AMOUNT_MISMATCH":
        return "AMOUNT_MISMATCH"

    if "orphan" in reason or (
        "original" in reason and "missing" in reason
    ):
        return "ORPHAN_REVERSAL"

    if "multiple" in reason or "duplicate" in reason:
        return "DUPLICATE_OR_AMBIGUOUS"

    if "reversal" in reason and (
        "incomplete" in reason or "inconsistent" in reason
    ):
        return "REVERSAL_INCOMPLETE"

    if "missing records" in reason:
        return "MISSING_SOURCE"

    if status == "NEEDS_REVIEW":
        return "NEEDS_REVIEW"

    return status


def calculate_discrepancy_amount(row):
    """
    Calculate a discrepancy only when the original matcher
    explicitly identified an amount mismatch.
    """

    if str(row.get("original_match_status", "")).upper() != (
        "AMOUNT_MISMATCH"
    ):
        return pd.NA

    amounts = pd.to_numeric(
        pd.Series([
            row.get("cbs_amount"),
            row.get("cms_amount"),
            row.get("visa_amount"),
        ]),
        errors="coerce",
    ).dropna()

    if len(amounts) < 2:
        return pd.NA

    return round(float(amounts.max() - amounts.min()), 2)


def recommend_action(category):
    """Provide an investigation recommendation, not an automatic action."""

    recommendations = {
        "AMOUNT_MISMATCH": (
            "Investigate the amount variance and verify source records "
            "before considering an adjustment."
        ),
        "MISSING_SOURCE": (
            "Investigate the missing source record and obtain supporting "
            "posting or presentment evidence."
        ),
        "DUPLICATE_OR_AMBIGUOUS": (
            "Review duplicate or ambiguous events. Do not auto-adjust."
        ),
        "REVERSAL_INCOMPLETE": (
            "Verify reversal evidence across CBS, CMS and Visa before "
            "considering any adjustment."
        ),
        "ORPHAN_REVERSAL": (
            "Locate the original transaction and verify the reversal "
            "reference."
        ),
        "NEEDS_REVIEW": (
            "Manually investigate the case using the available source "
            "records."
        ),
    }

    return recommendations.get(
        category,
        "Investigate the unresolved case and verify supporting evidence.",
    )


def generate_open_exceptions(cases):
    unresolved = cases[
        cases["status"]
        .astype(str)
        .str.strip()
        .str.upper()
        .isin(UNRESOLVED_STATUSES)
    ].copy()

    unresolved["category"] = unresolved.apply(
        classify_exception,
        axis=1,
    )

    unresolved["discrepancy_amount"] = unresolved.apply(
        calculate_discrepancy_amount,
        axis=1,
    )

    unresolved["recommended_action"] = unresolved["category"].apply(
        recommend_action
    )

    output_columns = [
        "case_id",
        "business_key",
        "category",
        "discrepancy_amount",
        "age_days",
        "tat_status",
        "recommended_action",
        "reason",
    ]

    exceptions = unresolved[output_columns].copy()

    output_path = OUTPUT_DIR / "open_exceptions.csv"
    exceptions.to_csv(output_path, index=False)

    print(f"Open exceptions generated: {len(exceptions)}")
    print(f"Saved to: {output_path}")

    return exceptions


def _event_metrics(events, source):
    """Calculate daily event counts and amounts for one source."""

    source_events = events[
        events["source"].astype(str).str.upper() == source
    ].copy()

    source_events["event_group"] = (
        source_events["event_group"]
        .astype(str)
        .str.upper()
    )

    source_events["amount_magnitude"] = pd.to_numeric(
        source_events["amount_magnitude"],
        errors="coerce",
    ).fillna(0)

    result = {
        f"{source.lower()}_event_count": len(source_events),
        f"{source.lower()}_total_amount": (
            source_events["amount_magnitude"].sum()
        ),
    }

    for group in ["ORIGINAL", "REVERSAL", "EXISTING_ADJUSTMENT"]:
        group_events = source_events[
            source_events["event_group"] == group
        ]

        result[f"{source.lower()}_{group.lower()}_count"] = len(
            group_events
        )

        result[f"{source.lower()}_{group.lower()}_amount"] = (
            group_events["amount_magnitude"].sum()
        )

    # Debit/credit direction is available for CBS and TTUM_CBS.
    if source in {"CBS", "TTUM_CBS"}:
        directions = (
            source_events["debit_credit"]
            .fillna("")
            .astype(str)
            .str.strip()
            .str.upper()
        )

        for direction, label in [("D", "debit"), ("C", "credit")]:
            selected = source_events[directions == direction]

            result[f"{source.lower()}_{label}_count"] = len(selected)

            result[f"{source.lower()}_{label}_amount"] = (
                selected["amount_magnitude"].sum()
            )

    return result


def generate_daily_summary(lifecycle, normalized_events):
    """
    Generate daily lifecycle snapshots and source-level activity.

    Source metrics represent events whose event_date equals run_date.
    Lifecycle and TAT metrics represent the case position on that date.
    """

    lifecycle = lifecycle.copy()
    events = normalized_events.copy()

    lifecycle["run_date"] = pd.to_datetime(
        lifecycle["run_date"],
        errors="coerce",
    )

    lifecycle["transaction_date"] = pd.to_datetime(
        lifecycle["transaction_date"],
        errors="coerce",
    )

    events["event_date"] = pd.to_datetime(
        events["event_date"],
        errors="coerce",
    )

    events["amount_magnitude"] = pd.to_numeric(
        events["amount_magnitude"],
        errors="coerce",
    )

    run_dates = sorted(
        lifecycle["run_date"].dropna().unique()
    )

    summary_rows = []

    for run_date in run_dates:
        snapshot = lifecycle[
            lifecycle["run_date"] == run_date
        ].copy()

        snapshot["normalized_status"] = (
            snapshot["case_status"]
            .astype(str)
            .str.strip()
            .str.upper()
            .str.replace(" ", "_", regex=False)
        )

        row = {
            "run_date": pd.Timestamp(run_date).strftime("%Y-%m-%d"),
            "total_cases": snapshot["case_id"].nunique(),
        }

        # Case status counts for this daily snapshot.
        for status, column in [
            ("RECONCILED", "reconciled_cases"),
            ("OPEN", "open_cases"),
            ("NEEDS_REVIEW", "needs_review_cases"),
            ("EXCEPTION", "exception_cases"),
            ("PARTIALLY_REVERSED", "partially_reversed_cases"),
            ("REVERSED", "reversed_cases"),
        ]:
            row[column] = snapshot.loc[
                snapshot["normalized_status"] == status,
                "case_id",
            ].nunique()

        # Calculate age from the original transaction date.
        snapshot["age_days"] = (
            pd.Timestamp(run_date) - snapshot["transaction_date"]
        ).dt.days

        unresolved = snapshot[
            snapshot["normalized_status"].isin(
                UNRESOLVED_STATUSES
            )
        ]

        known_age = unresolved[
            unresolved["age_days"].notna()
        ]

        row["within_tat_cases"] = int(
            known_age["age_days"].between(0, 3).sum()
        )

        row["due_today_cases"] = int(
            (known_age["age_days"] == 4).sum()
        )

        row["overdue_cases"] = int(
            (known_age["age_days"] > 4).sum()
        )

        row["age_not_calculated_cases"] = int(
            unresolved["age_days"].isna().sum()
        )

        row["age_0_3_cases"] = row["within_tat_cases"]
        row["age_4_cases"] = row["due_today_cases"]
        row["age_5_plus_cases"] = row["overdue_cases"]

        # Source activity for this event date.
        daily_events = events[
            events["event_date"] == pd.Timestamp(run_date)
        ].copy()

        for source in ["CBS", "CMS", "VISA", "TTUM_CBS"]:
            row.update(_event_metrics(daily_events, source))

        summary_rows.append(row)

    summary = pd.DataFrame(summary_rows)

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

    normalized_events = pd.read_csv(
        OUTPUT_DIR / "normalized_events.csv"
    )

    generate_open_exceptions(cases)
    generate_daily_summary(lifecycle, normalized_events)


if __name__ == "__main__":
    main()

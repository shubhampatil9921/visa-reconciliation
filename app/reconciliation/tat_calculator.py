
import pandas as pd


RUN_DATE = pd.Timestamp("2026-10-11")

# These statuses represent cases with no outstanding
# reconciliation action for TAT purposes.
RESOLVED_STATUSES = {
    "RECONCILED",
    "REVERSED",
    "PARTIALLY_REVERSED",
}


def calculate_tat(
    consolidated_cases,
    lifecycle,
    run_date=RUN_DATE,
):
    required_case_columns = [
        "case_id",
        "business_key",
        "status",
        "reason",
    ]

    required_lifecycle_columns = [
        "case_id",
        "run_date",
        "transaction_date",
    ]

    for column in required_case_columns:
        if column not in consolidated_cases.columns:
            raise ValueError(
                f"Missing consolidated case column: {column}"
            )

    for column in required_lifecycle_columns:
        if column not in lifecycle.columns:
            raise ValueError(
                f"Missing lifecycle column: {column}"
            )

    # Select the latest daily snapshot for each case.
    lifecycle = lifecycle.copy()

    lifecycle["run_date"] = pd.to_datetime(
        lifecycle["run_date"],
        errors="coerce",
    )

    lifecycle["transaction_date"] = pd.to_datetime(
        lifecycle["transaction_date"],
        errors="coerce",
    )

    # Use only lifecycle snapshots available on or before run_date.
    run_date = pd.Timestamp(run_date)

    if pd.isna(run_date):
        raise ValueError("Invalid run date.")

    latest_lifecycle = (
        lifecycle[
            lifecycle["run_date"] <= run_date
        ]
        .sort_values("run_date")
        .drop_duplicates(
            subset=["case_id"],
            keep="last",
        )
        [["case_id", "transaction_date"]]
    )

    # Consolidated cases provide the final status.
    cases = consolidated_cases.copy()

    cases = cases.merge(
        latest_lifecycle,
        on="case_id",
        how="left",
    )

    cases["transaction_date"] = pd.to_datetime(
        cases["transaction_date"],
        errors="coerce",
    )

    age_days = (
        run_date - cases["transaction_date"]
    ).dt.days

    cases["age_days"] = age_days

    def get_tat_status(row):

        status = str(row["status"]).upper()

        # Resolved cases are not overdue financial actions.
        if status in RESOLVED_STATUSES:
            return "NOT_APPLICABLE"

        # An original transaction date is unavailable.
        if pd.isna(row["transaction_date"]):
            return "NOT_CALCULATED"

        if row["age_days"] < 0:
            raise ValueError(
                f"Transaction date is after run date: "
                f"{row['case_id']}"
            )

        if row["age_days"] > 4:
            return "OVERDUE"

        if row["age_days"] == 4:
            return "DUE_TODAY"

        return "WITHIN_TAT"

    cases["tat_status"] = cases.apply(
        get_tat_status,
        axis=1,
    )

    cases["transaction_date"] = (
        cases["transaction_date"]
        .dt.strftime("%Y-%m-%d")
    )

    # Keep missing dates and ages blank in the CSV.
    cases["age_days"] = cases["age_days"].astype("Int64")

    return cases


import pandas as pd

from app.reconciliation.tat_calculator import (
    calculate_tat,
)


def main():

    consolidated_cases = pd.read_csv(
        "data/output/consolidated_cases.csv"
    )

    lifecycle = pd.read_csv(
        "data/output/case_lifecycle.csv"
    )

    report = calculate_tat(
        consolidated_cases,
        lifecycle,
    )

    output_path = "data/output/reconciliation_cases.csv"

    report.to_csv(
        output_path,
        index=False,
    )

    print("\nTAT CALCULATION SUMMARY")
    print("-----------------------")

    print(f"Total cases: {len(report)}")

    print("\nCase statuses:")
    print(report["status"].value_counts().to_string())

    print("\nTAT statuses:")
    print(report["tat_status"].value_counts().to_string())

    print("\nCase details:")
    print(
        report[
            [
                "business_key",
                "transaction_date",
                "age_days",
                "status",
                "tat_status",
            ]
        ].to_string(index=False)
    )

    print(f"\nSaved to: {output_path}")


if __name__ == "__main__":
    main()

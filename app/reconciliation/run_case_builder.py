
import pandas as pd

from app.reconciliation.case_builder import (
    build_reconciliation_cases,
)


def main():
    original_matches = pd.read_csv(
        "data/output/original_match_results.csv"
    )

    reversal_matches = pd.read_csv(
        "data/output/reversal_match_results.csv"
    )

    cases = build_reconciliation_cases(
        original_matches,
        reversal_matches,
    )

    output_path = "data/output/consolidated_cases.csv"

    cases.to_csv(output_path, index=False)

    print("CONSOLIDATED RECONCILIATION CASES")
    print("--------------------------------")
    print(f"Total cases: {len(cases)}")

    print("\nStatus counts:")
    print(cases["status"].value_counts().to_string())

    print("\nFinancial outcomes:")
    print(
        cases["financial_outcome"].value_counts().to_string()
    )

    print("\nCase details:")
    print(
        cases[
            [
                "business_key",
                "financial_outcome",
                "status",
                "reason",
            ]
        ].to_string(index=False)
    )

    print(f"\nSaved to: {output_path}")


if __name__ == "__main__":
    main()

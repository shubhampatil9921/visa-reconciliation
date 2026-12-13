
from pathlib import Path
import pandas as pd
from app.database.db import get_connection
from app.reconciliation.ttum_engine import generate_ttum_proposals
from app.database.persistence import save_ttum_proposals

BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_DIR = BASE_DIR / "data" / "input"
OUTPUT_DIR = BASE_DIR / "data" / "output"


def main():
    cases = pd.read_csv(
        OUTPUT_DIR / "reconciliation_cases.csv"
    )

    normalized_events = pd.read_csv(
        OUTPUT_DIR / "normalized_events.csv"
    )

    existing_ttum = pd.read_csv(
        INPUT_DIR / "TTUM_CBS.csv"
    )

    # Load proposals saved during previous runs.
    with get_connection() as connection:
        previous_proposals = pd.read_sql_query(
            """
            SELECT case_id, debit_credit
            FROM ttum_proposals
            """,
            connection,
        )
    proposals = generate_ttum_proposals(
        reconciliation_cases=cases,
        normalized_events=normalized_events,
        existing_ttum=existing_ttum,
        previous_proposals=previous_proposals,
    )

    output_path = OUTPUT_DIR / "ttum_proposals.csv"

    proposals.to_csv(output_path, index=False)
    save_ttum_proposals(proposals)

    print(f"TTUM proposals generated: {len(proposals)}")
    print(f"Output saved to: {output_path}")

    if proposals.empty:
        print("No eligible TTUM adjustments found.")
    else:
        print("\nGenerated proposals:")
        print(proposals.to_string(index=False))


if __name__ == "__main__":
    main()

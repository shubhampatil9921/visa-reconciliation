
from pathlib import Path
import pandas as pd

from app.reconciliation.reversal_matcher import (
    match_reversal_events,
)


BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    BASE_DIR / "data" / "output" / "normalized_events.csv"
)

OUTPUT_FILE = (
    BASE_DIR / "data" / "output" / "reversal_match_results.csv"
)


def main():
    events = pd.read_csv(INPUT_FILE, dtype=str)

    results = match_reversal_events(events)

    results.to_csv(OUTPUT_FILE, index=False)

    print("\nREVERSAL MATCHING SUMMARY")
    print("=" * 40)

    print(f"Reversal groups processed: {len(results)}")

    if not results.empty:
        print("\nSource matching statuses:")
        print(results["source_match_status"].value_counts())

        print("\nReversal statuses:")
        print(results["reversal_status"].value_counts())

    print(f"\nOutput saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()

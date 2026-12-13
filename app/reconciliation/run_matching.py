
from pathlib import Path
import pandas as pd

from app.reconciliation.matcher import match_original_events


BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_FILE = BASE_DIR / "data" / "output" / "normalized_events.csv"
OUTPUT_FILE = BASE_DIR / "data" / "output" / "original_match_results.csv"


def main():
    events = pd.read_csv(INPUT_FILE, dtype=str)

    results = match_original_events(events)

    results.to_csv(OUTPUT_FILE, index=False)

    print("\nORIGINAL MATCHING SUMMARY")
    print("=" * 40)

    print(f"Business keys processed: {len(results)}")

    print("\nMatch statuses:")
    print(results["match_status"].value_counts())

    print(f"\nOutput saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()

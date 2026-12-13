
from pathlib import Path

import pandas as pd

from app.reconciliation.normalizer import normalize_all_sources


BASE_DIR = Path(__file__).resolve().parents[2]
OUTPUT_DIR = BASE_DIR / "data" / "output"

SOURCE_FILES = {
    "CBS": "cbs_valid.csv",
    "CMS": "cms_valid.csv",
    "VISA": "visa_valid.csv",
    "TTUM_CBS": "ttum_cbs_valid.csv",
}


def main():
    source_data = {}

    # Load only records that passed ingestion validation.
    for source, file_name in SOURCE_FILES.items():
        file_path = OUTPUT_DIR / file_name

        source_data[source] = pd.read_csv(
            file_path,
            dtype=str,
            keep_default_na=False,
        )

    normalized_events, source_mapping = normalize_all_sources(
        source_data
    )

    normalized_events.to_csv(
        OUTPUT_DIR / "normalized_events.csv",
        index=False,
    )

    source_mapping.to_csv(
        OUTPUT_DIR / "source_event_mapping.csv",
        index=False,
    )

    print("\nNORMALIZATION SUMMARY")
    print("=" * 40)

    print(f"Normalized events: {len(normalized_events)}")
    print(f"Source mappings: {len(source_mapping)}")

    print("\nEvent groups:")
    print(normalized_events["event_group"].value_counts())

    print("\nNormalized output saved successfully.")


if __name__ == "__main__":
    main()

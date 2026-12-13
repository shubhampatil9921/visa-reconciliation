
from pathlib import Path

import pandas as pd

from app.ingestion.validators import validate_source


BASE_DIR = Path(__file__).resolve().parents[2]
INPUT_DIR = BASE_DIR / "data" / "input"
OUTPUT_DIR = BASE_DIR / "data" / "output"

SOURCE_FILES = {
    "CBS": "CBS.csv",
    "CMS": "CMS.csv",
    "VISA": "VISA.csv",
    "TTUM_CBS": "TTUM_CBS.csv",
}


def ingest_all_sources():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    all_errors = []

    for source, file_name in SOURCE_FILES.items():
        file_path = INPUT_DIR / file_name

        print(f"\nProcessing {file_name}...")

        if not file_path.exists():
            print(f"ERROR: File not found: {file_path}")
            continue

        # Read values as strings to preserve the original input.
        df = pd.read_csv(
            file_path,
            dtype=str,
            keep_default_na=False,
        )

        valid_df, rejected_df, errors_df = validate_source(
            source,
            df,
        )

        # Save accepted and rejected records separately.
        valid_df.to_csv(
            OUTPUT_DIR / f"{source.lower()}_valid.csv",
            index=False,
        )

        rejected_df.to_csv(
            OUTPUT_DIR / f"{source.lower()}_rejected.csv",
            index=False,
        )

        if not errors_df.empty:
            all_errors.append(errors_df)

        print(f"Total records: {len(df)}")
        print(f"Valid records: {len(valid_df)}")
        print(f"Rejected records: {len(rejected_df)}")
        print(f"Validation errors: {len(errors_df)}")

    # Combine errors from all four sources.
    if all_errors:
        combined_errors = pd.concat(
            all_errors,
            ignore_index=True,
        )
    else:
        combined_errors = pd.DataFrame(columns=[
            "source", "row_id", "field", "error_code", "message"
        ])

    combined_errors.to_csv(
        OUTPUT_DIR / "validation_errors.csv",
        index=False,
    )

    print("\n" + "=" * 50)
    print("INGESTION SUMMARY")
    print("=" * 50)
    print(f"Total validation errors: {len(combined_errors)}")
    print(f"Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    ingest_all_sources()

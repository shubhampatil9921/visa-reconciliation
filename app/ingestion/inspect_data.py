
from pathlib import Path
import pandas as pd


# Project input directory
BASE_DIR = Path(__file__).resolve().parents[2]
INPUT_DIR = BASE_DIR / "data" / "input"

FILES = ["CBS.csv", "CMS.csv", "VISA.csv", "TTUM_CBS.csv"]


def inspect_csv(file_name):
    file_path = INPUT_DIR / file_name

    print("\n" + "=" * 60)
    print(f"INSPECTING: {file_name}")
    print("=" * 60)

    # Read all columns as strings to preserve original values
    df = pd.read_csv(file_path, dtype=str)

    print(f"\nShape: {df.shape}")

    print("\nColumns:")
    print(df.columns.tolist())

    print("\nData types:")
    print(df.dtypes)

    print("\nMissing values:")
    print(df.isnull().sum())

    print("\nSample records:")
    print(df.head(5).to_string(index=False))

    print("\nDuplicate rows:", df.duplicated().sum())

    # Inspect unique identifiers
    id_columns = {
        "CBS.csv": ["transaction_id"],
        "CMS.csv": ["event_id"],
        "VISA.csv": ["visa_id"],
        "TTUM_CBS.csv": ["ttum_id"],
    }

    for column in id_columns[file_name]:
        print(f"\nUnique {column}: {df[column].nunique()}")
        print(f"Duplicate {column}: {df[column].duplicated().sum()}")

    # Inspect categorical values
    categorical_columns = [
        "txn_type",
        "debit_credit",
        "event_type",
        "event_status",
        "currency",
    ]

    print("\nCategorical column values:")
    for column in categorical_columns:
        if column in df.columns:
            print(f"{column}: {df[column].unique().tolist()}")


def main():
    for file_name in FILES:
        inspect_csv(file_name)


if __name__ == "__main__":
    main()

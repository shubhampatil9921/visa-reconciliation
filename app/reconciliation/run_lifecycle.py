
import pandas as pd

from app.reconciliation.lifecycle_tracker import track_lifecycle


def main():
    input_path = "data/output/normalized_events.csv"
    output_path = "data/output/case_lifecycle.csv"

    normalized_events = pd.read_csv(input_path)

    lifecycle = track_lifecycle(normalized_events)

    lifecycle.to_csv(output_path, index=False)

    print("LIFECYCLE TRACKING SUMMARY")
    print("-------------------------")
    print(f"Daily case records: {len(lifecycle)}")
    print(f"Unique cases: {lifecycle['case_id'].nunique()}")

    print("\nCase statuses by day:")
    print(
        lifecycle.groupby(
            ["run_date", "case_status"]
        ).size().to_string()
    )

    print(f"\nOutput saved to: {output_path}")


if __name__ == "__main__":
    main()

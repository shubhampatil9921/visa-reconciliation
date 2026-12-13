
import argparse
import os
from datetime import date
from pathlib import Path

import pandas as pd

from app.ingestion.csv_reader import ingest_all_sources
from app.database.db import initialize_database, get_connection
from app.database.persistence import (
    save_reconciliation_data,
    save_ttum_proposals,
)
from app.reconciliation.normalizer import normalize_all_sources
from app.reconciliation.matcher import match_original_events
from app.reconciliation.reversal_matcher import match_reversal_events
from app.reconciliation.lifecycle_tracker import track_lifecycle
from app.reconciliation.case_builder import build_reconciliation_cases
from app.reconciliation.tat_calculator import calculate_tat
from app.reconciliation.ttum_engine import generate_ttum_proposals
from app.reporting.report_generator import (
    generate_open_exceptions,
    generate_daily_summary,
)


BASE_DIR = Path(__file__).resolve().parents[1]
INPUT_DIR = BASE_DIR / "data" / "input"
OUTPUT_DIR = BASE_DIR / "data" / "output"

SOURCE_FILES = {
    "CBS": "CBS.csv",
    "CMS": "CMS.csv",
    "VISA": "VISA.csv",
    "TTUM_CBS": "TTUM_CBS.csv",
}

VALID_FILES = {
    "CBS": "cbs_valid.csv",
    "CMS": "cms_valid.csv",
    "VISA": "visa_valid.csv",
    "TTUM_CBS": "ttum_cbs_valid.csv",
}


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Visa Debit Card Reconciliation Pipeline"
    )

    parser.add_argument(
        "--run-date",
        default="2026-10-11",
        help="Reconciliation run date in YYYY-MM-DD format.",
    )

    args = parser.parse_args()

    try:
        run_date = date.fromisoformat(args.run_date)
    except ValueError:
        parser.error("Run date must use YYYY-MM-DD format.")

    return run_date


def check_input_files():
    missing_files = [
        file_name
        for file_name in SOURCE_FILES.values()
        if not (INPUT_DIR / file_name).exists()
    ]

    if missing_files:
        raise FileNotFoundError(
            f"Missing input files: {missing_files}"
        )


def run_pipeline(run_date):
    # Ensure relative paths used by existing modules
    # resolve from the project root.
    os.chdir(BASE_DIR)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("\nVISA DEBIT CARD RECONCILIATION")
    print("=" * 50)
    print(f"Run date: {run_date}")

    # 1. Check inputs and initialize the database.
    check_input_files()
    initialize_database()

    # 2. Ingestion and validation.
    print("\nSTEP 1: INGESTION AND VALIDATION")

    ingest_all_sources()

    source_data = {}

    for source, file_name in VALID_FILES.items():
        file_path = OUTPUT_DIR / file_name

        source_data[source] = pd.read_csv(
            file_path,
            dtype=str,
            keep_default_na=False,
        )

    # 3. Normalize source events.
    print("\nSTEP 2: NORMALIZATION")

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

    print(f"Normalized events: {len(normalized_events)}")

    # 4. Original transaction matching.
    print("\nSTEP 3: ORIGINAL TRANSACTION MATCHING")

    original_matches = match_original_events(normalized_events)

    original_matches.to_csv(
        OUTPUT_DIR / "original_match_results.csv",
        index=False,
    )

    print(f"Business keys processed: {len(original_matches)}")

    # 5. Reversal matching.
    print("\nSTEP 4: REVERSAL MATCHING")

    reversal_matches = match_reversal_events(normalized_events)

    reversal_matches.to_csv(
        OUTPUT_DIR / "reversal_match_results.csv",
        index=False,
    )

    print(f"Reversal groups processed: {len(reversal_matches)}")

    # 6. Track case lifecycle up to the selected run date.
    print("\nSTEP 5: CASE LIFECYCLE")

    lifecycle = track_lifecycle(
        normalized_events,
        run_date=run_date,
    )

    lifecycle.to_csv(
        OUTPUT_DIR / "case_lifecycle.csv",
        index=False,
    )

    print(f"Daily lifecycle records: {len(lifecycle)}")

    # 7. Build consolidated reconciliation cases.
    print("\nSTEP 6: CASE CONSOLIDATION")

    cases = build_reconciliation_cases(
        original_matches,
        reversal_matches,
    )

    cases.to_csv(
        OUTPUT_DIR / "consolidated_cases.csv",
        index=False,
    )

    print(f"Total reconciliation cases: {len(cases)}")

    # 8. Calculate TAT using the selected run date.
    print("\nSTEP 7: TAT CALCULATION")

    reconciliation_cases = calculate_tat(
        cases,
        lifecycle,
        run_date=run_date,
    )

    reconciliation_cases.to_csv(
        OUTPUT_DIR / "reconciliation_cases.csv",
        index=False,
    )

    print("\nTAT status counts:")
    print(
        reconciliation_cases["tat_status"]
        .value_counts()
        .to_string()
    )

    # 9. Persist reconciliation data before TTUM proposals,
    # because proposals reference existing reconciliation cases.
    print("\nSTEP 8: DATABASE PERSISTENCE")

    save_reconciliation_data(run_date.isoformat())

    # 10. Load existing TTUM records and previously saved proposals.
    existing_ttum = pd.read_csv(
        INPUT_DIR / SOURCE_FILES["TTUM_CBS"],
        dtype=str,
        keep_default_na=False,
    )

    with get_connection() as connection:
        previous_proposals = pd.read_sql_query(
            """
            SELECT case_id, debit_credit
            FROM ttum_proposals
            """,
            connection,
        )

    # 11. Generate and save TTUM proposals.
    print("\nSTEP 9: TTUM PROPOSALS")

    proposals = generate_ttum_proposals(
        reconciliation_cases=reconciliation_cases,
        normalized_events=normalized_events,
        existing_ttum=existing_ttum,
        previous_proposals=previous_proposals,
        run_date=run_date,
    )

    proposals.to_csv(
        OUTPUT_DIR / "ttum_proposals.csv",
        index=False,
    )

    save_ttum_proposals(proposals)

    print(f"TTUM proposals generated: {len(proposals)}")

    # 12. Generate final reports.
    print("\nSTEP 10: REPORT GENERATION")

    generate_open_exceptions(reconciliation_cases)
    generate_daily_summary(lifecycle, normalized_events)

    # Final summary.
    print("\n" + "=" * 50)
    print("RECONCILIATION PIPELINE COMPLETED")
    print("=" * 50)

    print(f"Run date: {run_date}")
    print(f"Total cases: {len(reconciliation_cases)}")
    print(f"TTUM proposals: {len(proposals)}")
    print(f"Output directory: {OUTPUT_DIR}")


def main():
    run_date = parse_arguments()
    run_pipeline(run_date)


if __name__ == "__main__":
    main()


import pandas as pd

from app.database.db import get_connection


def save_reconciliation_cases():

    file_path = "data/output/consolidated_cases.csv"

    cases = pd.read_csv(file_path)

    with get_connection() as connection:

        for _, case in cases.iterrows():

            connection.execute("""
                INSERT INTO reconciliation_cases (
                    case_id,
                    business_key,
                    pan_token,
                    auth_code,
                    currency,
                    cbs_event_ids,
                    cms_event_ids,
                    visa_event_ids,
                    cbs_amount,
                    cms_amount,
                    visa_amount,
                    original_match_status,
                    reversal_source_status,
                    financial_outcome,
                    status,
                    reason
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(case_id) DO UPDATE SET
                    business_key = excluded.business_key,
                    pan_token = excluded.pan_token,
                    auth_code = excluded.auth_code,
                    currency = excluded.currency,
                    cbs_event_ids = excluded.cbs_event_ids,
                    cms_event_ids = excluded.cms_event_ids,
                    visa_event_ids = excluded.visa_event_ids,
                    cbs_amount = excluded.cbs_amount,
                    cms_amount = excluded.cms_amount,
                    visa_amount = excluded.visa_amount,
                    original_match_status = excluded.original_match_status,
                    reversal_source_status = excluded.reversal_source_status,
                    financial_outcome = excluded.financial_outcome,
                    status = excluded.status,
                    reason = excluded.reason
            """, (
                case["case_id"],
                case["business_key"],
                case["pan_token"],
                case["auth_code"],
                case["currency"],
                case["cbs_event_ids"],
                case["cms_event_ids"],
                case["visa_event_ids"],
                str(case["cbs_amount"]) if pd.notna(case["cbs_amount"]) else None,
                str(case["cms_amount"]) if pd.notna(case["cms_amount"]) else None,
                str(case["visa_amount"]) if pd.notna(case["visa_amount"]) else None,
                case["original_match_status"],
                case["reversal_source_status"],
                case["financial_outcome"],
                case["status"],
                case["reason"],
            ))

        total_cases = connection.execute(
            "SELECT COUNT(*) FROM reconciliation_cases"
        ).fetchone()[0]

    print(f"Cases processed: {len(cases)}")
    print(f"Total cases stored in database: {total_cases}")


if __name__ == "__main__":
    save_reconciliation_cases()

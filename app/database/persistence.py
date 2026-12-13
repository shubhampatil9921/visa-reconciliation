
import pandas as pd
from decimal import Decimal, InvalidOperation
from app.database.db import get_connection


def save_reconciliation_data(run_date):

    events = pd.read_csv(
        "data/output/normalized_events.csv"
    )

    cases = pd.read_csv(
        "data/output/consolidated_cases.csv"
    )

    with get_connection() as connection:

        # 1. Save source events without creating duplicates.
        for _, event in events.iterrows():

            connection.execute("""
                INSERT INTO source_events (
                    source,
                    source_event_id,
                    normalized_event_id,
                    event_type,
                    event_date,
                    business_key,
                    amount_magnitude,
                    currency
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(source, source_event_id) DO UPDATE SET
                    normalized_event_id = excluded.normalized_event_id,
                    event_type = excluded.event_type,
                    event_date = excluded.event_date,
                    amount_magnitude = excluded.amount_magnitude,
                    currency = excluded.currency
            """, (
                event["source"],
                event["source_event_id"],
                event["normalized_event_id"],
                event["event_type"],
                event["event_date"],
                None,
                str(event["amount_magnitude"]),
                event["currency"],
            ))

        # 2. Save or update reconciliation cases.
        for _, case in cases.iterrows():

            connection.execute("""
                INSERT INTO reconciliation_cases (
                    case_id, business_key, pan_token, auth_code,
                    currency, cbs_event_ids, cms_event_ids,
                    visa_event_ids, cbs_amount, cms_amount,
                    visa_amount, original_amount, reversal_amount,
                    residual_amount, original_match_status,
                    reversal_source_status, financial_outcome,
                    status, reason
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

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
                    original_amount = excluded.original_amount,
                    reversal_amount = excluded.reversal_amount,
                    residual_amount = excluded.residual_amount,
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
                str(case["original_amount"]) if pd.notna(case["original_amount"]) else None,
                str(case["reversal_amount"]) if pd.notna(case["reversal_amount"]) else None,
                str(case["residual_amount"]) if pd.notna(case["residual_amount"]) else None,
                case["original_match_status"],
                case["reversal_source_status"],
                case["financial_outcome"],
                case["status"],
                case["reason"],
            ))

        # 3. Record this execution.
        connection.execute("""
            INSERT INTO reconciliation_runs (
                run_date,
                total_cases,
                run_status
            )
            VALUES (?, ?, ?)
        """, (
            run_date,
            len(cases),
            "SUCCESS",
        ))

        # 4. Read final database counts.
        source_count = connection.execute(
            "SELECT COUNT(*) FROM source_events"
        ).fetchone()[0]

        case_count = connection.execute(
            "SELECT COUNT(*) FROM reconciliation_cases"
        ).fetchone()[0]

        run_count = connection.execute(
            "SELECT COUNT(*) FROM reconciliation_runs"
        ).fetchone()[0]

    print("\nDATABASE PERSISTENCE SUMMARY")
    print("----------------------------")
    print(f"Events processed: {len(events)}")
    print(f"Cases processed: {len(cases)}")
    print(f"Source events stored: {source_count}")
    print(f"Cases stored: {case_count}")
    print(f"Total reconciliation runs: {run_count}")


def save_ttum_proposals(proposals):
    """Persist TTUM proposals without inserting duplicate case/action pairs."""

    required_columns = {
        "proposal_id",
        "case_id",
        "debit_credit",
        "amount",
        "currency",
        "reason",
        "generated_date",
        "duplicate_check",
    }

    missing = required_columns - set(proposals.columns)

    if missing:
        raise ValueError(
            f"TTUM proposals are missing columns: {sorted(missing)}"
        )

    if proposals.empty:
        print("No TTUM proposals to save.")
        return

    inserted_count = 0
    skipped_count = 0

    with get_connection() as connection:

        for _, proposal in proposals.iterrows():

            proposal_id = str(proposal["proposal_id"]).strip()
            case_id = str(proposal["case_id"]).strip()
            direction = str(proposal["debit_credit"]).strip().upper()
            currency = str(proposal["currency"]).strip()
            reason = str(proposal["reason"]).strip()

            if not proposal_id or not case_id:
                raise ValueError("Proposal ID and case ID are required.")

            if direction not in {"D", "C"}:
                raise ValueError(
                    f"Invalid TTUM direction for {proposal_id}: {direction}"
                )

            if not currency or not reason:
                raise ValueError(
                    f"Currency and reason are required for {proposal_id}."
                )

            try:
                amount = Decimal(str(proposal["amount"]))

                if not amount.is_finite() or amount <= 0:
                    raise ValueError("Amount must be positive.")

            except (InvalidOperation, ValueError) as error:
                raise ValueError(
                    f"Invalid amount for proposal {proposal_id}."
                ) from error

            # Verify that the case exists before inserting the proposal.
            case_exists = connection.execute(
                """
                SELECT 1
                FROM reconciliation_cases
                WHERE case_id = ?
                """,
                (case_id,),
            ).fetchone()

            if case_exists is None:
                raise ValueError(
                    f"Reconciliation case does not exist: {case_id}"
                )

            cursor = connection.execute(
                """
                INSERT INTO ttum_proposals (
                    proposal_id,
                    case_id,
                    debit_credit,
                    amount,
                    currency,
                    reason,
                    generated_date,
                    duplicate_check
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(case_id, debit_credit) DO NOTHING
                """,
                (
                    proposal_id,
                    case_id,
                    direction,
                    str(amount),
                    currency,
                    reason,
                    proposal["generated_date"],
                    proposal["duplicate_check"],
                ),
            )

            if cursor.rowcount == 1:
                inserted_count += 1
            else:
                skipped_count += 1

        total_count = connection.execute(
            "SELECT COUNT(*) FROM ttum_proposals"
        ).fetchone()[0]

    print("\nTTUM PERSISTENCE SUMMARY")
    print("------------------------")
    print(f"New proposals saved: {inserted_count}")
    print(f"Duplicate proposals skipped: {skipped_count}")
    print(f"Total proposals in database: {total_count}")


if __name__ == "__main__":
    save_reconciliation_data("2026-10-11")

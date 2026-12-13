
import hashlib
from datetime import date, timedelta

import pandas as pd

from app.reconciliation.matcher import match_original_events
from app.reconciliation.reversal_matcher import match_reversal_events
from app.reconciliation.case_builder import build_reconciliation_cases


START_DATE = date(2026, 10, 5)
END_DATE = date(2026, 10, 11)


def generate_case_id(business_key):
    """
    Generate a deterministic case ID.
    The same business key always produces the same case ID.
    """
    key_hash = hashlib.sha256(
        business_key.encode("utf-8")
    ).hexdigest()[:12]

    return f"CASE-{key_hash.upper()}"


def get_lifecycle_status(match_status):
    """
    Convert matching results into reconciliation case statuses.
    """
    status_mapping = {
        "MATCHED": "Reconciled",
        "UNMATCHED": "Open",
        "AMOUNT_MISMATCH": "Exception",
        "NEEDS_REVIEW": "Needs Review",
    }

    return status_mapping[match_status]


def track_lifecycle(normalized_events, run_date=END_DATE):
    """
    Replay reconciliation from 5 October to the selected run date.

    Events become available on their event_date.
    Each business key retains the same case ID across days.
    """

    required_columns = [
        "event_date",
        "transaction_date",
        "event_group",
        "source",
        "pan_token",
        "auth_code",
        "currency",
    ]

    missing_columns = [
        col for col in required_columns
        if col not in normalized_events.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    events = normalized_events.copy()

    events["event_date"] = pd.to_datetime(
        events["event_date"],
        errors="coerce"
    ).dt.date

    events["transaction_date"] = pd.to_datetime(
        events["transaction_date"],
        errors="coerce"
    ).dt.date

    if events["event_date"].isna().any():
        raise ValueError("Invalid event_date found.")

    lifecycle_records = []

    end_date = pd.Timestamp(run_date).date()

    if end_date < START_DATE:
        raise ValueError(
            f"Run date cannot be before {START_DATE}."
        )

    current_date = START_DATE

    while current_date <= end_date:

        # Only include events available by this date.
        available_events = events[
            events["event_date"] <= current_date
        ].copy()

        # Match original transactions available by this date.
        original_matches = match_original_events(
            available_events
        )

        # Match reversal transactions available by this date.
        reversal_matches = match_reversal_events(
            available_events
        )
        
        if reversal_matches.empty:
            reversal_matches = pd.DataFrame(columns=[
                "business_key",
                "source_match_status",
                "reversal_status",
                "reversal_reason",
                "original_amount",
                "cbs_reversal_amount",
                "residual_amount",
                "cbs_reversal_ids",
                "cms_reversal_ids",
                "visa_reversal_ids",
            ])

        # Apply the same business rules used by final consolidation.
        daily_cases = build_reconciliation_cases(
            original_matches,
            reversal_matches,
        )

        # Keep the earliest original transaction date for each case.
        original_events = available_events[
            (available_events["event_group"] == "ORIGINAL")
            & (available_events["source"].isin(
                ["CBS", "CMS", "VISA"]
            ))
        ].copy()

        transaction_dates = {}

        for key, group in original_events.groupby(
            ["pan_token", "auth_code", "currency"],
            dropna=False,
        ):
            pan_token, auth_code, currency = key

            business_key = (
                f"{pan_token}|{auth_code}|{currency}"
            )

            valid_dates = group["transaction_date"].dropna()

            transaction_dates[business_key] = (
                min(valid_dates) if not valid_dates.empty else pd.NaT
            )

        # Record all consolidated cases, including orphan reversals.
        for _, case in daily_cases.iterrows():

            business_key = case["business_key"]

            lifecycle_records.append({
                "run_date": current_date,
                "case_id": case["case_id"],
                "business_key": business_key,
                "transaction_date": transaction_dates.get(
                    business_key, pd.NaT
                ),
                "cbs_event_ids": case["cbs_event_ids"],
                "cms_event_ids": case["cms_event_ids"],
                "visa_event_ids": case["visa_event_ids"],
                "cbs_amount": case["cbs_amount"],
                "cms_amount": case["cms_amount"],
                "visa_amount": case["visa_amount"],
                "match_status": case["original_match_status"],
                "case_status": case["status"].replace(
                    "_", " "
                ).title(),
                "reason": case["reason"],
            })

        current_date += timedelta(days=1)

    return pd.DataFrame(lifecycle_records)


import hashlib
from datetime import date, timedelta

import pandas as pd

from app.reconciliation.matcher import match_original_events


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


def track_lifecycle(normalized_events):
    """
    Replay reconciliation from 5 October to 11 October 2026.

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

    if events["transaction_date"].isna().any():
        raise ValueError("Invalid transaction_date found.")

    lifecycle_records = []

    current_date = START_DATE

    while current_date <= END_DATE:

        # Only include events available by this date.
        available_events = events[
            events["event_date"] <= current_date
        ].copy()

        # Match using the existing matching logic.
        match_results = match_original_events(
            available_events
        )

        # Keep the earliest transaction date for each case.
        original_events = available_events[
            (available_events["event_group"] == "ORIGINAL")
            & (available_events["source"].isin(
                ["CBS", "CMS", "VISA"]
            ))
        ].copy()

        if not match_results.empty:

            transaction_dates = {}

            for key, group in original_events.groupby(
                ["pan_token", "auth_code", "currency"],
                dropna=False,
            ):
                pan_token, auth_code, currency = key

                business_key = (
                    f"{pan_token}|{auth_code}|{currency}"
                )

                transaction_dates[business_key] = min(
                    group["transaction_date"]
                )

            for _, match in match_results.iterrows():

                business_key = match["business_key"]

                lifecycle_records.append({
                    "run_date": current_date,
                    "case_id": generate_case_id(business_key),
                    "business_key": business_key,
                    "transaction_date": transaction_dates[
                        business_key
                    ],
                    "cbs_event_ids": match["cbs_event_ids"],
                    "cms_event_ids": match["cms_event_ids"],
                    "visa_event_ids": match["visa_event_ids"],
                    "cbs_amount": match["cbs_amount"],
                    "cms_amount": match["cms_amount"],
                    "visa_amount": match["visa_amount"],
                    "match_status": match["match_status"],
                    "case_status": get_lifecycle_status(
                        match["match_status"]
                    ),
                    "reason": match["reason"],
                })

        current_date += timedelta(days=1)

    return pd.DataFrame(lifecycle_records)

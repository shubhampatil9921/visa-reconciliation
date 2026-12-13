
from decimal import Decimal

import pandas as pd


NORMALIZED_COLUMNS = [
    "normalized_event_id",
    "source",
    "source_event_id",
    "event_type",
    "event_group",
    "event_date",
    "transaction_date",
    "pan_token",
    "auth_code",
    "original_ref",
    "amount_magnitude",
    "currency",
    "debit_credit",
]


def get_event_group(source, event_type):
    """Classify a source event without losing its original type."""

    if source == "TTUM_CBS":
        return "EXISTING_ADJUSTMENT"

    if event_type in {"REVERSAL"}:
        return "REVERSAL"

    return "ORIGINAL"


def normalize_record(source, row):
    """Convert one source record into the common event structure."""

    if source == "CBS":
        source_id = row["transaction_id"]
        event_type = row["txn_type"]

        transaction_date = row["transaction_date"]
        event_date = row["transaction_date"]

        original_ref = row["reference_id"]

        # CBS may store debits as negative amounts.
        amount_magnitude = abs(Decimal(row["amount"]))

        debit_credit = row["debit_credit"]

    elif source == "CMS":
        source_id = row["event_id"]
        event_type = row["txn_type"]

        transaction_date = row["event_date"]
        event_date = row["event_date"]

        original_ref = row["original_ref"]

        amount_magnitude = Decimal(row["amount"])

        # CMS does not provide debit/credit direction.
        debit_credit = None

    elif source == "VISA":
        source_id = row["visa_id"]
        event_type = row["event_type"]

        transaction_date = row["txn_date"]
        event_date = row["clearing_date"]

        original_ref = row["original_ref"]

        amount_magnitude = Decimal(row["amount"])

        # VISA does not provide debit/credit direction.
        debit_credit = None

    elif source == "TTUM_CBS":
        source_id = row["ttum_id"]
        event_type = "EXISTING_TTUM"

        transaction_date = row["posting_date"]
        event_date = row["posting_date"]

        original_ref = row["source_case_id"]

        amount_magnitude = Decimal(row["amount"])

        debit_credit = row["debit_credit"]

    else:
        raise ValueError(f"Unsupported source: {source}")

    # Use a deterministic ID so reruns generate the same event ID.
    normalized_event_id = f"{source}:{source_id}"

    return {
        "normalized_event_id": normalized_event_id,
        "source": source,
        "source_event_id": source_id,
        "event_type": event_type,
        "event_group": get_event_group(source, event_type),
        "event_date": event_date,
        "transaction_date": transaction_date,
        "pan_token": row.get("pan_token"),
        "auth_code": row.get("auth_code"),
        "original_ref": original_ref,
        "amount_magnitude": str(amount_magnitude),
        "currency": row["currency"],
        "debit_credit": debit_credit,
    }


def normalize_source(source, df):
    """Normalize every valid record from one source."""

    records = []

    for _, row in df.iterrows():
        normalized_record = normalize_record(source, row)
        records.append(normalized_record)

    return pd.DataFrame(records, columns=NORMALIZED_COLUMNS)


def normalize_all_sources(source_data):
    """
    Normalize all sources.

    source_data format:
    {
        "CBS": cbs_dataframe,
        "CMS": cms_dataframe,
        "VISA": visa_dataframe,
        "TTUM_CBS": ttum_dataframe
    }

    Returns:
        normalized_events: combined normalized records
        source_mapping: original-to-normalized ID mapping
    """

    normalized_frames = []

    for source, df in source_data.items():
        normalized_df = normalize_source(source, df)
        normalized_frames.append(normalized_df)

    if normalized_frames:
        normalized_events = pd.concat(
            normalized_frames,
            ignore_index=True,
        )
    else:
        normalized_events = pd.DataFrame(
            columns=NORMALIZED_COLUMNS
        )

    source_mapping = normalized_events[
        ["source", "source_event_id", "normalized_event_id"]
    ].copy()

    return normalized_events, source_mapping

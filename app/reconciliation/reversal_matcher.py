
from decimal import Decimal, InvalidOperation

import pandas as pd


SOURCES = ["CBS", "CMS", "VISA"]

REVERSAL_KEY_COLUMNS = [
    "pan_token",
    "auth_code",
    "currency",
    "original_ref",
]


def to_decimal(value):
    """Convert an amount to Decimal safely."""
    if pd.isna(value) or str(value).strip() == "":
        return None

    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


def format_amount(value):
    """Format Decimal amounts for CSV output."""
    if value is None:
        return None

    return str(value)


def match_reversal_events(normalized_events):
    """
    Match reversal events using:
        pan_token + auth_code + currency + original_ref

    Compare cumulative CBS reversal amount with the original
    CBS transaction amount to identify partial and full reversals.

    Calculate the remaining transaction amount after reversals.
    """

    required_columns = [
        "source",
        "source_event_id",
        "event_group",
        "pan_token",
        "auth_code",
        "currency",
        "original_ref",
        "amount_magnitude",
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in normalized_events.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    events = normalized_events.copy()

    # Only CBS, CMS and VISA are transaction sources.
    transaction_events = events[
        events["source"].isin(SOURCES)
    ].copy()

    reversals = transaction_events[
        transaction_events["event_group"] == "REVERSAL"
    ].copy()

    originals = transaction_events[
        transaction_events["event_group"] == "ORIGINAL"
    ].copy()

    # Original CBS transactions are the baseline for
    # determining the partial/full reversal amount.
    original_cbs = originals[
        originals["source"] == "CBS"
    ]

    results = []

    grouped = reversals.groupby(
        REVERSAL_KEY_COLUMNS,
        dropna=False,
        sort=True,
    )

    for key, group in grouped:

        pan_token, auth_code, currency, original_ref = key

        source_records = {
            source: group[group["source"] == source]
            for source in SOURCES
        }

        source_counts = {
            source: len(records)
            for source, records in source_records.items()
        }

        source_ids = {}
        source_totals = {}

        for source, records in source_records.items():

            source_ids[source] = ",".join(
                records["source_event_id"].astype(str).tolist()
            )

            if records.empty:
                source_totals[source] = None
            else:
                amounts = [
                    to_decimal(value)
                    for value in records["amount_magnitude"]
                ]

                if any(amount is None for amount in amounts):
                    source_totals[source] = None
                else:
                    source_totals[source] = sum(
                        amounts, Decimal("0")
                    )

        # Find the original CBS transaction using the same
        # transaction identity and original reference.
        matching_originals = original_cbs[
            (original_cbs["pan_token"] == pan_token)
            & (original_cbs["auth_code"] == auth_code)
            & (original_cbs["currency"] == currency)
            & (original_cbs["original_ref"] == original_ref)
        ]

        if len(matching_originals) == 1:
            original_amount = to_decimal(
                matching_originals.iloc[0]["amount_magnitude"]
            )
            original_event_id = matching_originals.iloc[0][
                "source_event_id"
            ]
        else:
            original_amount = None
            original_event_id = None

        # Check whether reversal records are present
        # consistently across all three sources.
        if any(count == 0 for count in source_counts.values()):
            source_match_status = "UNMATCHED"

        elif any(count > 1 for count in source_counts.values()):
            source_match_status = "NEEDS_REVIEW"

        elif any(
            source_totals[source] is None
            for source in SOURCES
        ):
            source_match_status = "NEEDS_REVIEW"

        elif len(set(source_totals.values())) == 1:
            source_match_status = "MATCHED"

        else:
            source_match_status = "AMOUNT_MISMATCH"

        # Determine partial/full reversal using CBS amounts.
        cbs_reversal_amount = source_totals["CBS"]

        if original_amount is None:
            reversal_status = "NEEDS_REVIEW"
            reversal_reason = (
                "Original CBS transaction is missing or ambiguous."
            )

        elif cbs_reversal_amount is None:
            reversal_status = "NEEDS_REVIEW"
            reversal_reason = (
                "CBS reversal amount is missing or invalid."
            )

        elif cbs_reversal_amount <= 0:
            reversal_status = "NEEDS_REVIEW"
            reversal_reason = "Reversal amount must be positive."

        elif cbs_reversal_amount > original_amount:
            reversal_status = "NEEDS_REVIEW"
            reversal_reason = (
                "Cumulative reversal amount exceeds original amount."
            )

        elif cbs_reversal_amount == original_amount:
            reversal_status = "REVERSED"
            reversal_reason = "Full reversal of original transaction."

        else:
            reversal_status = "PARTIALLY_REVERSED"
            reversal_reason = "Partial reversal of original transaction."

        # Calculate the remaining transaction amount.
        residual_amount = None

        if (
            original_amount is not None
            and cbs_reversal_amount is not None
            and cbs_reversal_amount <= original_amount
        ):
            residual_amount = (
                original_amount - cbs_reversal_amount
            )

        results.append({
            "business_key": (
                f"{pan_token}|{auth_code}|{currency}|{original_ref}"
            ),
            "original_ref": original_ref,
            "original_cbs_event_id": original_event_id,
            "original_amount": format_amount(original_amount),
            "residual_amount": format_amount(residual_amount),

            "cbs_reversal_ids": source_ids["CBS"],
            "cms_reversal_ids": source_ids["CMS"],
            "visa_reversal_ids": source_ids["VISA"],

            "cbs_reversal_amount": format_amount(
                source_totals["CBS"]
            ),
            "cms_reversal_amount": format_amount(
                source_totals["CMS"]
            ),
            "visa_reversal_amount": format_amount(
                source_totals["VISA"]
            ),

            "cbs_reversal_count": source_counts["CBS"],
            "cms_reversal_count": source_counts["CMS"],
            "visa_reversal_count": source_counts["VISA"],

            "source_match_status": source_match_status,
            "reversal_status": reversal_status,
            "reversal_reason": reversal_reason,
        })

    return pd.DataFrame(results)

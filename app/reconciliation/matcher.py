
import pandas as pd
from decimal import Decimal

BUSINESS_KEY_COLUMNS = [
    "pan_token",
    "auth_code",
    "currency",
]

REQUIRED_COLUMNS = [
    "source",
    "source_event_id",
    "event_type",
    "event_group",
    "pan_token",
    "auth_code",
    "amount_magnitude",
    "currency",
]


def match_original_events(normalized_events):
    """
    Match original transaction events across CBS, CMS and VISA.

    Matching key:
        pan_token + auth_code + currency

    Multiple original events from the same source under one key
    are flagged for review instead of being added together.
    """

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in normalized_events.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    # TTUM adjustments and reversals are not original transactions.
    original_events = normalized_events[
        (normalized_events["event_group"] == "ORIGINAL")
        & (normalized_events["source"].isin(["CBS", "CMS", "VISA"]))
    ].copy()

    results = []

    grouped = original_events.groupby(
        BUSINESS_KEY_COLUMNS,
        dropna=False,
        sort=True,
    )

    for key, group in grouped:

        pan_token, auth_code, currency = key

        source_records = {
            source: group[group["source"] == source]
            for source in ["CBS", "CMS", "VISA"]
        }

        source_counts = {
            source: len(records)
            for source, records in source_records.items()
        }

        source_ids = {}
        source_amounts = {}

        for source, records in source_records.items():

            source_ids[source] = ",".join(
                records["source_event_id"].astype(str).tolist()
            )

            # Only report a single amount when there is exactly
            # one event from that source.
            if len(records) == 1:
                source_amounts[source] = records.iloc[0][
                    "amount_magnitude"
                ]
            else:
                source_amounts[source] = None

        # Multiple events from the same source under the same
        # business key must not be automatically double-counted.
        if any(count > 1 for count in source_counts.values()):

            match_status = "NEEDS_REVIEW"
            reason = (
                "Multiple original events found for the same "
                "business key in at least one source."
            )

        elif any(count == 0 for count in source_counts.values()):

            missing_sources = [
                source
                for source, count in source_counts.items()
                if count == 0
            ]

            match_status = "UNMATCHED"
            reason = (
                "Missing records from: "
                + ", ".join(missing_sources)
            )

        else:
            amounts = [
                Decimal(str(source_amounts["CBS"])),
                Decimal(str(source_amounts["CMS"])),
                Decimal(str(source_amounts["VISA"])),
            ]

            if amounts[0] == amounts[1] == amounts[2]:
                match_status = "MATCHED"
                reason = "All three sources have matching amounts."
            else:
                match_status = "AMOUNT_MISMATCH"
                reason = (
                    "CBS, CMS and VISA amounts do not match."
                )

        results.append({
            "business_key": (
                f"{pan_token}|{auth_code}|{currency}"
            ),
            "pan_token": pan_token,
            "auth_code": auth_code,
            "currency": currency,

            "cbs_event_ids": source_ids["CBS"],
            "cms_event_ids": source_ids["CMS"],
            "visa_event_ids": source_ids["VISA"],

            "cbs_amount": source_amounts["CBS"],
            "cms_amount": source_amounts["CMS"],
            "visa_amount": source_amounts["VISA"],

            "cbs_event_count": source_counts["CBS"],
            "cms_event_count": source_counts["CMS"],
            "visa_event_count": source_counts["VISA"],

            "match_status": match_status,
            "reason": reason,
        })

    return pd.DataFrame(results)

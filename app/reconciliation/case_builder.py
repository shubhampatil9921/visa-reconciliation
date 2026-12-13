
import hashlib

import pandas as pd


def generate_case_id(business_key):
    """Generate a stable case ID from the primary business key."""
    key_hash = hashlib.sha256(
        business_key.encode("utf-8")
    ).hexdigest()[:12]

    return f"CASE-{key_hash.upper()}"


def is_present(value):
    """Check whether a CSV value is present."""
    return (
        value is not None
        and not pd.isna(value)
        and str(value).strip() != ""
    )


def combine_ids(original_value, reversal_value):
    """Combine original and reversal source IDs."""
    ids = []

    for value in [original_value, reversal_value]:
        if is_present(value):
            ids.extend(
                item.strip()
                for item in str(value).split(",")
                if item.strip()
            )

    return ",".join(dict.fromkeys(ids))


def determine_case_status(original_match, reversal_match):
    """
    Determine the final reconciliation status.

    Priority:
    NEEDS_REVIEW > EXCEPTION > REVERSED/PARTIALLY_REVERSED
    > RECONCILED > OPEN
    """

    if original_match is None:
        return "NEEDS_REVIEW"

    original_status = original_match["match_status"]

    if original_status == "NEEDS_REVIEW":
        return "NEEDS_REVIEW"

    if original_status == "AMOUNT_MISMATCH":
        return "EXCEPTION"

    if reversal_match is not None:
        reversal_status = reversal_match["reversal_status"]
        source_status = reversal_match["source_match_status"]

        if reversal_status == "NEEDS_REVIEW":
            return "NEEDS_REVIEW"

        # A financially reversed transaction with missing or
        # mismatching reversal records is still an exception.
        if source_status != "MATCHED":
            return "EXCEPTION"

        if reversal_status == "REVERSED":
            return "REVERSED"

        if reversal_status == "PARTIALLY_REVERSED":
            return "PARTIALLY_REVERSED"

    if original_status == "MATCHED":
        return "RECONCILED"

    return "OPEN"


def build_reconciliation_cases(original_matches, reversal_matches):

    required_original = [
        "business_key",
        "match_status",
        "reason",
        "cbs_event_ids",
        "cms_event_ids",
        "visa_event_ids",
        "cbs_amount",
        "pan_token",
        "auth_code",
        "currency",
    ]

    required_reversal = [
        "business_key",
        "source_match_status",
        "reversal_status",
        "reversal_reason",
        "original_amount",
        "cbs_reversal_amount",
        "residual_amount",
    ]

    for column in required_original:
        if column not in original_matches.columns:
            raise ValueError(
                f"Missing original match column: {column}"
            )

    for column in required_reversal:
        if column not in reversal_matches.columns:
            raise ValueError(
                f"Missing reversal match column: {column}"
            )

    original_by_key = {
        row["business_key"]: row
        for _, row in original_matches.iterrows()
    }

    reversal_by_key = {}

    for _, row in reversal_matches.iterrows():
        # Reversal key contains the original_ref at the end.
        # Remove it to get the primary business key.
        business_key = str(row["business_key"]).rsplit("|", 1)[0]

        if business_key in reversal_by_key:
            raise ValueError(
                f"Multiple reversal groups found for {business_key}. "
                "Review before consolidating."
            )

        reversal_by_key[business_key] = row

    # Include orphan reversal keys as cases too.
    all_business_keys = sorted(
        set(original_by_key) | set(reversal_by_key)
    )

    results = []

    for business_key in all_business_keys:

        original = original_by_key.get(business_key)
        reversal = reversal_by_key.get(business_key)

        case_status = determine_case_status(
            original,
            reversal
        )

        if reversal is None:
            financial_outcome = "NONE"
        elif reversal["reversal_status"] == "REVERSED":
            financial_outcome = "FULLY_REVERSED"
        elif reversal["reversal_status"] == "PARTIALLY_REVERSED":
            financial_outcome = "PARTIALLY_REVERSED"
        else:
            financial_outcome = "UNKNOWN"

        original_reason = (
            original["reason"]
            if original is not None
            else "Original transaction is missing."
        )

        reversal_reason = (
            reversal["reversal_reason"]
            if reversal is not None
            else ""
        )

        reasons = [
            str(reason)
            for reason in [original_reason, reversal_reason]
            if is_present(reason)
        ]

        if reversal is not None:
            if reversal["source_match_status"] != "MATCHED":
                reasons.append(
                    "Reversal source records are incomplete or inconsistent."
                )

        if original is None:
            reasons.append(
                "Original transaction could not be linked to the reversal."
            )

        # Preserve reversal amounts and the remaining balance.
        original_amount = (
            reversal["original_amount"]
            if reversal is not None
            else None
        )

        reversal_amount = (
            reversal["cbs_reversal_amount"]
            if reversal is not None
            else None
        )

        residual_amount = (
            reversal["residual_amount"]
            if reversal is not None
            else None
        )

        results.append({
            "case_id": generate_case_id(business_key),
            "business_key": business_key,

            "pan_token": (
                original["pan_token"]
                if original is not None
                else str(business_key).split("|")[0]
            ),
            "auth_code": (
                original["auth_code"]
                if original is not None
                else str(business_key).split("|")[1]
            ),
            "currency": (
                original["currency"]
                if original is not None
                else str(business_key).split("|")[2]
            ),

            "cbs_event_ids": combine_ids(
                original["cbs_event_ids"] if original is not None else None,
                reversal["cbs_reversal_ids"] if reversal is not None else None,
            ),
            "cms_event_ids": combine_ids(
                original["cms_event_ids"] if original is not None else None,
                reversal["cms_reversal_ids"] if reversal is not None else None,
            ),
            "visa_event_ids": combine_ids(
                original["visa_event_ids"] if original is not None else None,
                reversal["visa_reversal_ids"] if reversal is not None else None,
            ),

            "cbs_amount": (
                original["cbs_amount"]
                if original is not None else None
            ),
            "cms_amount": (
                original["cms_amount"]
                if original is not None else None
            ),
            "visa_amount": (
                original["visa_amount"]
                if original is not None else None
            ),

            "original_amount": original_amount,
            "reversal_amount": reversal_amount,
            "residual_amount": residual_amount,

            "original_match_status": (
                original["match_status"]
                if original is not None else "MISSING"
            ),
            "reversal_source_status": (
                reversal["source_match_status"]
                if reversal is not None else "NOT_APPLICABLE"
            ),
            "financial_outcome": financial_outcome,
            "status": case_status,
            "reason": " ".join(reasons),
        })

    return pd.DataFrame(results)

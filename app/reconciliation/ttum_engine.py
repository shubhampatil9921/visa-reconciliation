
import hashlib
from decimal import Decimal, InvalidOperation

import pandas as pd


RUN_DATE = "2026-10-11"

PROPOSAL_COLUMNS = [
    "proposal_id",
    "case_id",
    "business_key",
    "debit_credit",
    "amount",
    "currency",
    "reason",
    "generated_date",
    "duplicate_check",
]


def _to_decimal(value):
    """Convert a valid amount into Decimal without float arithmetic."""
    if pd.isna(value):
        raise ValueError("Amount is missing.")

    amount = Decimal(str(value))

    if not amount.is_finite() or amount <= 0:
        raise ValueError("Amount must be a positive finite number.")

    return amount


def _proposal_id(case_id, direction):
    """Create a stable proposal ID for repeatable runs."""
    raw = f"{case_id}|{direction}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
    return f"TTUM-{digest.upper()}"


def generate_ttum_proposals(
    reconciliation_cases,
    normalized_events,
    existing_ttum,
    previous_proposals=None,
    run_date=RUN_DATE,
):
    required_case_columns = {
        "case_id",
        "business_key",
        "pan_token",
        "auth_code",
        "currency",
        "status",
        "tat_status",
    }

    required_event_columns = {
        "source",
        "source_event_id",
        "event_type",
        "event_group",
        "pan_token",
        "auth_code",
        "currency",
        "original_ref",
        "amount_magnitude",
        "debit_credit",
    }

    required_ttum_columns = {
        "ttum_id",
        "source_case_id",
        "debit_credit",
        "amount",
        "currency",
    }

    for name, dataframe, required in [
        ("reconciliation_cases", reconciliation_cases, required_case_columns),
        ("normalized_events", normalized_events, required_event_columns),
        ("existing_ttum", existing_ttum, required_ttum_columns),
    ]:
        missing = required - set(dataframe.columns)
        if missing:
            raise ValueError(
                f"{name} is missing columns: {sorted(missing)}"
            )

    if previous_proposals is None:
        previous_proposals = pd.DataFrame(
            columns=["case_id", "debit_credit"]
        )

    # Prevent proposals already represented by an exact case/action pair.
    existing_keys = set()

    for _, row in existing_ttum.iterrows():
        case_id = str(row["source_case_id"]).strip()
        direction = str(row["debit_credit"]).strip().upper()

        if case_id and direction in {"D", "C"}:
            existing_keys.add((case_id, direction))

    for _, row in previous_proposals.iterrows():
        case_id = str(row["case_id"]).strip()
        direction = str(row["debit_credit"]).strip().upper()

        if case_id and direction in {"D", "C"}:
            existing_keys.add((case_id, direction))

    proposals = []

    for _, case in reconciliation_cases.iterrows():

        case_id = str(case["case_id"]).strip()
        business_key = str(case["business_key"]).strip()

        # Only overdue exceptions qualify.
        if str(case["status"]).upper() != "EXCEPTION":
            continue

        if str(case["tat_status"]).upper() != "OVERDUE":
            continue

        pan_token = case["pan_token"]
        auth_code = case["auth_code"]
        currency = case["currency"]

        case_events = normalized_events[
            (normalized_events["pan_token"] == pan_token)
            & (normalized_events["auth_code"] == auth_code)
            & (normalized_events["currency"] == currency)
        ]

        # Exactly one original CBS purchase must be identifiable.
        original_cbs = case_events[
            (case_events["source"] == "CBS")
            & (case_events["event_group"] == "ORIGINAL")
            & (case_events["event_type"] == "PURCHASE")
        ]

        if len(original_cbs) != 1:
            continue

        original = original_cbs.iloc[0]
        original_ref = original["original_ref"]

        if pd.isna(original_ref) or not str(original_ref).strip():
            continue

        # The original purchase must be a debit.
        if str(original["debit_credit"]).strip().upper() != "D":
            continue

        reversals = case_events[
            (case_events["event_group"] == "REVERSAL")
            & (case_events["original_ref"] == original_ref)
        ]

        cms_reversals = reversals[
            reversals["source"] == "CMS"
        ]

        visa_reversals = reversals[
            reversals["source"] == "VISA"
        ]

        cbs_reversals = reversals[
            reversals["source"] == "CBS"
        ]

        # Both independent systems must confirm the reversal.
        if cms_reversals.empty or visa_reversals.empty:
            continue

        # Every CBS reversal must be a credit.
        if not cbs_reversals.empty:
            cbs_directions = (
                cbs_reversals["debit_credit"]
                .fillna("")
                .astype(str)
                .str.strip()
                .str.upper()
            )

            if not cbs_directions.eq("C").all():
                continue

        try:
            original_amount = _to_decimal(
                original["amount_magnitude"]
            )

            cms_total = sum(
                (_to_decimal(v) for v in cms_reversals["amount_magnitude"]),
                Decimal("0"),
            )

            visa_total = sum(
                (_to_decimal(v) for v in visa_reversals["amount_magnitude"]),
                Decimal("0"),
            )

            cbs_total = sum(
                (_to_decimal(v) for v in cbs_reversals["amount_magnitude"]),
                Decimal("0"),
            )

        except (ValueError, InvalidOperation):
            continue

        # CMS and Visa must agree.
        if cms_total != visa_total:
            continue

        confirmed_reversal = cms_total

        # Confirmed reversal cannot exceed the original purchase.
        if confirmed_reversal > original_amount:
            continue

        # No missing CBS credit means no proposal.
        if cbs_total >= confirmed_reversal:
            continue

        missing_credit = confirmed_reversal - cbs_total
        direction = "C"

        if (case_id, direction) in existing_keys:
            continue

        proposals.append({
            "proposal_id": _proposal_id(case_id, direction),
            "case_id": case_id,
            "business_key": business_key,
            "debit_credit": direction,
            "amount": str(missing_credit),
            "currency": currency,
            "reason": (
                f"CMS and Visa confirm reversal amount {confirmed_reversal}. "
                f"CBS has recorded {cbs_total} in reversal credits. "
                f"Missing CBS reversal credit: {missing_credit}."
            ),
            "generated_date": pd.Timestamp(run_date).strftime("%Y-%m-%d"),
            "duplicate_check": "NO_EXISTING_MATCH",
        })

        # Prevent duplicate proposals within this run.
        existing_keys.add((case_id, direction))

    return pd.DataFrame(proposals, columns=PROPOSAL_COLUMNS)

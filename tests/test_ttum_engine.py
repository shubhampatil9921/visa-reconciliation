
import pandas as pd

from app.reconciliation.ttum_engine import generate_ttum_proposals


def make_test_data():
    case_id = "CASE-TEST001"

    cases = pd.DataFrame([{
        "case_id": case_id,
        "business_key": "TOKEN-TEST|AUTH-001|INR",
        "pan_token": "TOKEN-TEST",
        "auth_code": "AUTH-001",
        "currency": "INR",
        "status": "EXCEPTION",
        "tat_status": "OVERDUE",
    }])

    events = pd.DataFrame([
        {
            "source": "CBS",
            "source_event_id": "CBS-001",
            "event_type": "PURCHASE",
            "event_group": "ORIGINAL",
            "pan_token": "TOKEN-TEST",
            "auth_code": "AUTH-001",
            "currency": "INR",
            "original_ref": "REF-001",
            "amount_magnitude": 750,
            "debit_credit": "D",
        },
        {
            "source": "CMS",
            "source_event_id": "CMS-REV-001",
            "event_type": "REVERSAL",
            "event_group": "REVERSAL",
            "pan_token": "TOKEN-TEST",
            "auth_code": "AUTH-001",
            "currency": "INR",
            "original_ref": "REF-001",
            "amount_magnitude": 750,
        },
        {
            "source": "VISA",
            "source_event_id": "VISA-REV-001",
            "event_type": "REVERSAL",
            "event_group": "REVERSAL",
            "pan_token": "TOKEN-TEST",
            "auth_code": "AUTH-001",
            "currency": "INR",
            "original_ref": "REF-001",
            "amount_magnitude": 750,
        },
    ])

    existing_ttum = pd.DataFrame(columns=[
        "ttum_id",
        "source_case_id",
        "debit_credit",
        "amount",
        "currency",
    ])

    return case_id, cases, events, existing_ttum


def generate(cases, events, existing_ttum, previous_proposals=None):
    return generate_ttum_proposals(
        reconciliation_cases=cases,
        normalized_events=events,
        existing_ttum=existing_ttum,
        previous_proposals=previous_proposals,
    )


def test_generates_credit_for_missing_cbs_reversal():
    _, cases, events, existing_ttum = make_test_data()

    proposals = generate(cases, events, existing_ttum)

    assert len(proposals) == 1
    assert proposals.iloc[0]["amount"] == "750"
    assert proposals.iloc[0]["debit_credit"] == "C"


def test_rejects_when_cms_and_visa_amounts_do_not_match():
    _, cases, events, existing_ttum = make_test_data()

    events.loc[events["source"] == "CMS", "amount_magnitude"] = 700

    proposals = generate(cases, events, existing_ttum)

    assert proposals.empty


def test_rejects_duplicate_cms_reversal_when_totals_do_not_match():
    _, cases, events, existing_ttum = make_test_data()

    duplicate = events[
        events["source"] == "CMS"
    ].copy()

    duplicate["source_event_id"] = "CMS-REV-DUPLICATE"

    events = pd.concat(
        [events, duplicate],
        ignore_index=True,
    )

    proposals = generate(cases, events, existing_ttum)

    assert proposals.empty


def test_does_not_generate_proposal_if_matching_existing_ttum_exists():
    case_id, cases, events, existing_ttum = make_test_data()

    existing_ttum = pd.DataFrame([{
        "ttum_id": "TT-EXISTING",
        "source_case_id": case_id,
        "debit_credit": "C",
        "amount": 750,
        "currency": "INR",
    }])

    proposals = generate(cases, events, existing_ttum)

    assert proposals.empty


def test_does_not_generate_duplicate_previous_proposal():
    case_id, cases, events, existing_ttum = make_test_data()

    previous_proposals = pd.DataFrame([{
        "case_id": case_id,
        "debit_credit": "C",
    }])

    proposals = generate(
        cases,
        events,
        existing_ttum,
        previous_proposals,
    )

    assert proposals.empty


def test_proposes_only_remaining_amount_for_partial_cbs_reversal():
    _, cases, events, existing_ttum = make_test_data()

    # CBS has already recorded a ₹200 reversal credit.
    cbs_reversal = events.iloc[0].copy()
    cbs_reversal["source_event_id"] = "CBS-REV-001"
    cbs_reversal["event_type"] = "REVERSAL"
    cbs_reversal["event_group"] = "REVERSAL"
    cbs_reversal["amount_magnitude"] = 200
    cbs_reversal["debit_credit"] = "C"

    events = pd.concat(
        [events, pd.DataFrame([cbs_reversal])],
        ignore_index=True,
    )

    proposals = generate(cases, events, existing_ttum)

    assert len(proposals) == 1
    assert proposals.iloc[0]["amount"] == "550"
    assert proposals.iloc[0]["debit_credit"] == "C"


def test_rejects_cbs_reversal_with_wrong_debit_direction():
    _, cases, events, existing_ttum = make_test_data()

    # CBS reversal is incorrectly recorded as a debit.
    cbs_reversal = events.iloc[0].copy()
    cbs_reversal["source_event_id"] = "CBS-REV-001"
    cbs_reversal["event_type"] = "REVERSAL"
    cbs_reversal["event_group"] = "REVERSAL"
    cbs_reversal["amount_magnitude"] = 200
    cbs_reversal["debit_credit"] = "D"

    events = pd.concat(
        [events, pd.DataFrame([cbs_reversal])],
        ignore_index=True,
    )

    proposals = generate(cases, events, existing_ttum)

    assert proposals.empty


def test_does_not_propose_for_case_within_tat():
    _, cases, events, existing_ttum = make_test_data()

    cases.loc[0, "tat_status"] = "WITHIN_TAT"

    proposals = generate(cases, events, existing_ttum)

    assert proposals.empty


def test_rejects_reversal_amount_exceeding_original_purchase():
    _, cases, events, existing_ttum = make_test_data()

    events.loc[
        events["source"].isin(["CMS", "VISA"]),
        "amount_magnitude",
    ] = 800

    proposals = generate(cases, events, existing_ttum)

    assert proposals.empty


def test_rejects_multiple_original_cbs_purchases():
    _, cases, events, existing_ttum = make_test_data()

    duplicate_original = events[
        (events["source"] == "CBS")
        & (events["event_group"] == "ORIGINAL")
    ].copy()

    duplicate_original["source_event_id"] = "CBS-002"

    events = pd.concat(
        [events, duplicate_original],
        ignore_index=True,
    )

    proposals = generate(cases, events, existing_ttum)

    assert proposals.empty


import sqlite3
import pandas as pd

from app.database import persistence


def test_save_ttum_proposal_to_database(tmp_path, monkeypatch):

    # Create a separate temporary database.
    test_db = tmp_path / "test_reconciliation.db"

    def test_connection():
        connection = sqlite3.connect(test_db)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    # Redirect persistence.py to the temporary database.
    monkeypatch.setattr(
        persistence,
        "get_connection",
        test_connection,
    )

    # Create the minimum required tables.
    with test_connection() as connection:

        connection.execute("""
            CREATE TABLE reconciliation_cases (
                case_id TEXT PRIMARY KEY
            )
        """)

        connection.execute("""
            CREATE TABLE ttum_proposals (
                proposal_id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL,
                debit_credit TEXT NOT NULL,
                amount TEXT NOT NULL,
                currency TEXT NOT NULL,
                reason TEXT NOT NULL,
                generated_date TEXT NOT NULL,
                duplicate_check TEXT NOT NULL,
                FOREIGN KEY(case_id)
                    REFERENCES reconciliation_cases(case_id),
                UNIQUE(case_id, debit_credit)
            )
        """)

        connection.execute("""
            INSERT INTO reconciliation_cases (case_id)
            VALUES ('CASE-TEST-001')
        """)

    # Create one synthetic proposal.
    proposals = pd.DataFrame([{
        "proposal_id": "TTUM-TEST-001",
        "case_id": "CASE-TEST-001",
        "debit_credit": "C",
        "amount": 750,
        "currency": "INR",
        "reason": "Synthetic test: missing CBS reversal credit.",
        "generated_date": "2026-10-11",
        "duplicate_check": "NEW",
    }])

    # Save the proposal.
    persistence.save_ttum_proposals(proposals)

    # Attempt to save the same proposal a second time.
    persistence.save_ttum_proposals(proposals)

    # Verify that the proposal was stored correctly.
    with test_connection() as connection:

        saved = connection.execute("""
            SELECT
                proposal_id,
                case_id,
                debit_credit,
                amount,
                currency
            FROM ttum_proposals
        """).fetchone()

        count = connection.execute(
            "SELECT COUNT(*) FROM ttum_proposals"
        ).fetchone()[0]

    assert saved == (
        "TTUM-TEST-001",
        "CASE-TEST-001",
        "C",
        "750",
        "INR",
    )

    assert count == 1

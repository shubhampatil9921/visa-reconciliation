
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DB_PATH = BASE_DIR / "data" / "reconciliation.db"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS source_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                source_event_id TEXT NOT NULL,
                normalized_event_id TEXT,
                event_type TEXT,
                event_date TEXT,
                business_key TEXT,
                amount_magnitude TEXT,
                currency TEXT,
                UNIQUE(source, source_event_id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS reconciliation_cases (
                case_id TEXT PRIMARY KEY,
                business_key TEXT NOT NULL UNIQUE,
                pan_token TEXT,
                auth_code TEXT,
                currency TEXT,
                cbs_event_ids TEXT,
                cms_event_ids TEXT,
                visa_event_ids TEXT,
                cbs_amount TEXT,
                cms_amount TEXT,
                visa_amount TEXT,
                original_amount TEXT,
                reversal_amount TEXT,
                residual_amount TEXT,
                original_match_status TEXT,
                reversal_source_status TEXT,
                financial_outcome TEXT,
                status TEXT NOT NULL,
                reason TEXT
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS reconciliation_runs (
                run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_date TEXT NOT NULL,
                started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                total_cases INTEGER DEFAULT 0,
                run_status TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS ttum_proposals (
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
            CREATE INDEX IF NOT EXISTS idx_cases_status
            ON reconciliation_cases(status)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_cases_business_key
            ON reconciliation_cases(business_key)
        """)
        
        # Safely upgrade existing databases.
        case_columns = {
            row[1] for row in connection.execute(
                "PRAGMA table_info(reconciliation_cases)"
            ).fetchall()
        }

        for column in (
            "original_amount",
            "reversal_amount",
            "residual_amount",
        ):
            if column not in case_columns:
                connection.execute(
                    f"ALTER TABLE reconciliation_cases "
                    f"ADD COLUMN {column} TEXT"
                )

        proposal_columns = {
            row[1] for row in connection.execute(
                "PRAGMA table_info(ttum_proposals)"
            ).fetchall()
        }

        if "currency" not in proposal_columns:
            connection.execute("""
                ALTER TABLE ttum_proposals
                ADD COLUMN currency TEXT
            """)

    print("Database initialized successfully.")
    print(f"Database location: {DB_PATH}")

if __name__ == "__main__":
    initialize_database()
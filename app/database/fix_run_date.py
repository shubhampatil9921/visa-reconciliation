
from app.database.db import get_connection

with get_connection() as connection:
    connection.execute("""
        UPDATE reconciliation_runs
        SET run_date = ?
        WHERE run_id = 1
    """, ("2026-10-11",))

print("Existing run date corrected.")

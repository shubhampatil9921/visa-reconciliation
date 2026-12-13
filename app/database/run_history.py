

from app.database.db import get_connection


def record_reconciliation_run(total_cases, run_status="SUCCESS"):

    run_date = "2026-10-11"

    with get_connection() as connection:

        cursor = connection.execute("""
            INSERT INTO reconciliation_runs (
                run_date,
                total_cases,
                run_status
            )
            VALUES (?, ?, ?)
        """, (
            run_date,
            total_cases,
            run_status,
        ))

        run_id = cursor.lastrowid

    print("Reconciliation run recorded.")
    print(f"Run ID: {run_id}")
    print(f"Run date: {run_date}")
    print(f"Total cases: {total_cases}")
    print(f"Status: {run_status}")


def show_reconciliation_runs():

    with get_connection() as connection:

        rows = connection.execute("""
            SELECT
                run_id,
                run_date,
                started_at,
                total_cases,
                run_status
            FROM reconciliation_runs
            ORDER BY run_id
        """).fetchall()

    print("\nRECONCILIATION RUN HISTORY")
    print("--------------------------")

    for row in rows:
        print(row)


if __name__ == "__main__":

    record_reconciliation_run(total_cases=15)

    show_reconciliation_runs()

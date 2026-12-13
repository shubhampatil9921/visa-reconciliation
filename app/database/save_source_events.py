
import pandas as pd

from app.database.db import get_connection


def save_source_events():

    file_path = "data/output/normalized_events.csv"
    events = pd.read_csv(file_path)

    with get_connection() as connection:

        for _, event in events.iterrows():

            connection.execute("""
                INSERT INTO source_events (
                    source,
                    source_event_id,
                    normalized_event_id,
                    event_type,
                    event_date,
                    business_key,
                    amount_magnitude,
                    currency
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(source, source_event_id) DO UPDATE SET
                    normalized_event_id = excluded.normalized_event_id,
                    event_type = excluded.event_type,
                    event_date = excluded.event_date,
                    business_key = excluded.business_key,
                    amount_magnitude = excluded.amount_magnitude,
                    currency = excluded.currency
            """, (
                event["source"],
                event["source_event_id"],
                event["normalized_event_id"],
                event["event_type"],
                event["event_date"],
                None,  # Business key is assigned during matching.
                str(event["amount_magnitude"]),
                event["currency"],
            ))

        total_events = connection.execute(
            "SELECT COUNT(*) FROM source_events"
        ).fetchone()[0]

    print(f"Events processed: {len(events)}")
    print(f"Total source events stored: {total_events}")


if __name__ == "__main__":
    save_source_events()

"""
05 - Backfill-safe daily load (Airflow 3)

What it shows:
  - Each run processes exactly one day, taken from the run's logical date ({{ ds }}),
    never datetime.now(), so a backfill for last month loads last month's data
  - CronDataIntervalTimetable, so a daily run covers the PREVIOUS day and starts after it ends.
    In Airflow 3 a plain cron string ("@daily", "0 3 * * *") uses CronTriggerTimetable by default
    ([scheduler] create_cron_data_intervals = False): logical date = run time and
    data_interval_start == data_interval_end, so "the run's interval" is empty
  - Delete-then-insert for that day inside ONE transaction: rerunning a date replaces it
    (the BigQuery equivalent is WRITE_TRUNCATE on table$YYYYMMDD, or a MERGE scoped to the date)
  - A row-count check after the load
  - How to backfill it in Airflow 3:
      airflow backfill create --dag-id freshcart_backfill_safe_daily_load \
          --from-date 2026-11-01 --to-date 2026-11-07 --reprocess-behavior completed

Data: fictional FreshCart orders generated from the date, written to a local SQLite file
  (/tmp/freshcart/warehouse.db). No cloud account needed.

Run it:
  - Locally:  python 05_backfill_safe_daily_load.py
    It loads two days, reruns the first one, and prints the row counts to show nothing doubled.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from airflow.sdk import CronDataIntervalTimetable, dag, task

DB_PATH = Path("/tmp/freshcart/warehouse.db")


def fake_orders_for(day: str) -> list[tuple]:
    """Deterministic fake source rows for one day (same input -> same output)."""
    seed = int(day.replace("-", "")) % 7 + 3      # 3 to 9 orders per day
    return [(int(day.replace("-", "")) * 100 + i, i % 5 + 1, day, "delivered") for i in range(seed)]


@dag(
    dag_id="freshcart_backfill_safe_daily_load",
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone="UTC"),   # run for day D just after D ends
    start_date=datetime(2026, 11, 1),
    catchup=False,
    max_active_runs=1,                            # SQLite allows one writer; BigQuery could go higher
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
    tags=["freshcart", "example"],
)
def freshcart_backfill_safe_daily_load():
    @task
    def load_day(ds: str | None = None) -> int:
        day = ds
        rows = fake_orders_for(day)
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(DB_PATH) as conn:    # commits on success, rolls back on error
            conn.execute(
                "CREATE TABLE IF NOT EXISTS orders "
                "(order_id INTEGER PRIMARY KEY, customer_id INTEGER, order_date TEXT, status TEXT)"
            )
            conn.execute("DELETE FROM orders WHERE order_date = ?", (day,))
            conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?)", rows)
        print(f"Loaded {len(rows)} orders for {day}")
        return len(rows)

    @task
    def check_count(expected: int, ds: str | None = None) -> None:
        day = ds
        with sqlite3.connect(DB_PATH) as conn:
            (actual,) = conn.execute("SELECT COUNT(*) FROM orders WHERE order_date = ?", (day,)).fetchone()
        if actual != expected:
            raise ValueError(f"{day}: expected {expected} rows, found {actual}")
        print(f"{day}: {actual} rows, as expected")

    check_count(load_day())


dag_object = freshcart_backfill_safe_daily_load()

if __name__ == "__main__":
    for day in (20, 21, 20):                      # the second 20 is a rerun
        dag_object.test(logical_date=datetime(2026, 11, day, tzinfo=timezone.utc))
    with sqlite3.connect(DB_PATH) as conn:
        print(conn.execute("SELECT order_date, COUNT(*) FROM orders GROUP BY order_date").fetchall())

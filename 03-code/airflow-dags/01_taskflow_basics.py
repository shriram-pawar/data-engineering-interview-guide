"""
01 - TaskFlow basics (Airflow 3)

What it shows:
  - The TaskFlow API (@dag / @task) with imports from airflow.sdk
  - Passing small values between tasks (return values become XComs)
  - Retries, timeouts and max_active_runs set once in the DAG
  - An idempotent load: each run overwrites the output file for its own date,
    so retries and reruns give the same result

Data: a few fictional FreshCart order lines, generated in the DAG. No cloud account needed.

Run it:
  - Locally without a scheduler:  python 01_taskflow_basics.py
  - In the Docker setup from 07-practice-environments/airflow-local.md: copy this file into dags/
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from airflow.sdk import dag, task

OUTPUT_DIR = Path("/tmp/freshcart/daily_totals")


@dag(
    dag_id="freshcart_taskflow_basics",
    schedule="0 6 * * *",                      # every day at 06:00 UTC
    start_date=datetime(2026, 11, 1),
    catchup=False,
    max_active_runs=1,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
        "execution_timeout": timedelta(minutes=10),
    },
    tags=["freshcart", "example"],
)
def freshcart_taskflow_basics():
    @task
    def extract(ds: str | None = None) -> list[dict]:
        """Pretend to read the order lines for the run date from a source system."""
        return [
            {"order_id": 101, "product": "Oat Milk 1L", "quantity": 2, "unit_price": 2.50, "order_date": ds},
            {"order_id": 101, "product": "Granola 500g", "quantity": 1, "unit_price": 4.00, "order_date": ds},
            {"order_id": 102, "product": "Rice Crackers", "quantity": 3, "unit_price": 1.80, "order_date": ds},
        ]

    @task
    def transform(lines: list[dict]) -> dict:
        """Aggregate order lines into one row of daily totals."""
        revenue = round(sum(line["quantity"] * line["unit_price"] for line in lines), 2)
        orders = len({line["order_id"] for line in lines})
        return {"order_date": lines[0]["order_date"], "orders": orders, "revenue": revenue}

    @task
    def validate(totals: dict) -> dict:
        """Fail the run instead of loading bad numbers."""
        if totals["orders"] == 0 or totals["revenue"] <= 0:
            raise ValueError(f"Suspicious totals: {totals}")
        return totals

    @task
    def load(totals: dict) -> str:
        """Overwrite this date's file, so a rerun replaces rather than duplicates."""
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        path = OUTPUT_DIR / f"{totals['order_date']}.json"
        path.write_text(json.dumps(totals))
        return str(path)

    load(validate(transform(extract())))


dag_object = freshcart_taskflow_basics()

if __name__ == "__main__":
    dag_object.test(logical_date=datetime(2026, 11, 20, tzinfo=timezone.utc))

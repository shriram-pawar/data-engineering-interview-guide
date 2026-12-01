"""
02 - Asset-aware scheduling (Airflow 3)

What it shows:
  - A producer DAG that marks an Asset as updated and attaches metadata (row count)
  - A consumer DAG scheduled on that Asset instead of a time, which reads the metadata
  - Why this beats ExternalTaskSensor: the consumer runs when the data changes,
    with no schedules to line up

Data: fictional FreshCart orders. No cloud account needed (the asset URI is only a name).

Run it:
  - In the Docker setup from 07-practice-environments/airflow-local.md: copy this file into dags/,
    unpause both DAGs, trigger freshcart_orders_producer, and watch freshcart_orders_report start.
  - Locally: python 02_asset_aware_scheduling.py runs the producer once.
"""

from __future__ import annotations

from datetime import datetime, timezone

from airflow.sdk import Asset, Metadata, dag, task

orders_asset = Asset("bigquery://my-project/freshcart/orders")


@dag(
    dag_id="freshcart_orders_producer",
    schedule="@daily",
    start_date=datetime(2026, 11, 1),
    catchup=False,
    tags=["freshcart", "example", "assets"],
)
def freshcart_orders_producer():
    @task(outlets=[orders_asset])
    def load_orders():
        rows_loaded = 42                          # pretend we loaded 42 orders
        # Attach details to the asset event; consumers can read them.
        yield Metadata(orders_asset, {"row_count": rows_loaded})

    load_orders()


@dag(
    dag_id="freshcart_orders_report",
    schedule=[orders_asset],                      # runs after each update of the asset
    start_date=datetime(2026, 11, 1),
    catchup=False,
    tags=["freshcart", "example", "assets"],
)
def freshcart_orders_report():
    @task
    def build_report(triggering_asset_events=None):
        events = (triggering_asset_events or {}).get(orders_asset, [])
        for event in events:
            print(f"Orders table updated with {event.extra.get('row_count')} rows; rebuilding report")
        if not events:
            print("Started manually: no asset event to read")

    build_report()


producer = freshcart_orders_producer()
consumer = freshcart_orders_report()

if __name__ == "__main__":
    producer.test(logical_date=datetime(2026, 11, 20, tzinfo=timezone.utc))

"""
04 - Idempotent GCS -> BigQuery daily load (Airflow 3, Google provider)

What it shows:
  - A deferrable sensor that waits for the day's files without holding a worker slot
  - A load job into ONE partition (table$YYYYMMDD) with WRITE_TRUNCATE, so a rerun or backfill
    replaces that day's data instead of appending duplicates
  - A data check after the load that fails the run if the partition is empty
  - Everything keyed on the run's logical date ({{ ds }}), never on "today"
  - CronDataIntervalTimetable, so the 03:00 run on 21 Nov has ds = 2026-11-20 and loads the
    previous day. With a plain cron string, Airflow 3 would set ds to the run day itself

Needs: a Google Cloud project, apache-airflow-providers-google, and a BigQuery table
  my-project.freshcart.orders partitioned by order_date (DAY). Placeholders below
  (my-project, my-bucket) must be replaced.

Run it: on Managed Service for Apache Airflow (formerly Cloud Composer), upload to the environment's
  dags/ folder. Locally, it only parses unless you configure a google_cloud_default connection.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow.providers.google.cloud.operators.bigquery import BigQueryCheckOperator
from airflow.providers.google.cloud.sensors.gcs import GCSObjectsWithPrefixExistenceSensor
from airflow.providers.google.cloud.transfers.gcs_to_bigquery import GCSToBigQueryOperator
from airflow.sdk import CronDataIntervalTimetable, dag

PROJECT = "my-project"
BUCKET = "my-bucket"
TABLE = f"{PROJECT}.freshcart.orders"


@dag(
    dag_id="freshcart_gcs_to_bigquery_daily",
    schedule=CronDataIntervalTimetable("0 3 * * *", timezone="UTC"),
    start_date=datetime(2026, 11, 1),
    catchup=False,
    max_active_runs=3,                            # backfills can run a few days in parallel
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10)},
    tags=["freshcart", "example", "gcp"],
)
def freshcart_gcs_to_bigquery_daily():
    wait_for_files = GCSObjectsWithPrefixExistenceSensor(
        task_id="wait_for_files",
        bucket=BUCKET,
        prefix="landing/orders/{{ ds }}/",
        deferrable=True,                          # the triggerer waits, not a worker
        timeout=60 * 60 * 4,                      # give up (and alert) after 4 hours
    )

    load_partition = GCSToBigQueryOperator(
        task_id="load_partition",
        bucket=BUCKET,
        source_objects=["landing/orders/{{ ds }}/*.csv"],
        destination_project_dataset_table=TABLE + "${{ ds_nodash }}",   # only this day's partition
        source_format="CSV",
        skip_leading_rows=1,
        schema_fields=[
            {"name": "order_id", "type": "INT64", "mode": "REQUIRED"},
            {"name": "customer_id", "type": "INT64", "mode": "REQUIRED"},
            {"name": "order_date", "type": "DATE", "mode": "REQUIRED"},
            {"name": "status", "type": "STRING", "mode": "NULLABLE"},
        ],
        write_disposition="WRITE_TRUNCATE",       # replace the partition on every run
        create_disposition="CREATE_NEVER",        # the table (and its partitioning) is managed elsewhere
        deferrable=True,
    )

    check_not_empty = BigQueryCheckOperator(
        task_id="check_not_empty",
        sql=f"SELECT COUNT(*) > 0 FROM `{TABLE}` WHERE order_date = '{{{{ ds }}}}'",
        use_legacy_sql=False,
    )

    wait_for_files >> load_partition >> check_not_empty


freshcart_gcs_to_bigquery_daily()

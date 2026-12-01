# airflow dags

Add notes and examples on airflow dags here. See the parent README for guidance.

## Files

Example DAGs for **Airflow 3** (tested on Apache Airflow 3.4.0). Each file's header says what it shows and how to run it.

| File | Shows | Needs a cloud account? |
|---|---|---|
| [`01_taskflow_basics.py`](01_taskflow_basics.py) | TaskFlow API, retries and timeouts, an idempotent file load | No |
| [`02_asset_aware_scheduling.py`](02_asset_aware_scheduling.py) | A producer DAG updating an Asset with metadata; a consumer DAG scheduled on it | No |
| [`03_dynamic_task_mapping.py`](03_dynamic_task_mapping.py) | `expand()`, `partial()`, readable map indexes, a concurrency cap and a reduce step | No |
| [`04_gcs_to_bigquery_idempotent.py`](04_gcs_to_bigquery_idempotent.py) | Deferrable GCS sensor, loading one BigQuery partition with `WRITE_TRUNCATE`, a data check | Yes (Google Cloud) |
| [`05_backfill_safe_daily_load.py`](05_backfill_safe_daily_load.py) | Loads keyed on the logical date, delete-then-insert in one transaction, `CronDataIntervalTimetable`, `airflow backfill create` | No |

**Run the local ones** (01, 02, 03, 05) without a scheduler:

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install "apache-airflow==3.4.0" \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.0/constraints-3.11.txt"
export AIRFLOW_HOME="$HOME/airflow-home" AIRFLOW__CORE__LOAD_EXAMPLES=False   # outside the repo
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/03-code/airflow-dags"   # dag.test() needs the DAG in this folder
airflow db migrate
python 03-code/airflow-dags/05_backfill_safe_daily_load.py
```

Or copy the files into the `dags/` folder of the [Docker setup](../../07-practice-environments/airflow-local.md). DAG 04 also needs `pip install "apache-airflow-providers-google"` and a Google Cloud connection; without them it only parses.

**One Airflow 3 change to know:** a plain cron string (`"@daily"`, `"0 3 * * *"`) now uses `CronTriggerTimetable`, so `{{ ds }}` is the run's own date and the data interval is empty. DAGs 04 and 05 use `CronDataIntervalTimetable` so a daily run covers the previous day, as in Airflow 2.

**Related:** [Airflow and Composer questions](../../04-question-bank/gcp/airflow-composer-interview-qa.md) · [Airflow cheat sheet](../../06-cheat-sheets/airflow-concepts.md) · [Composer use cases](../../02-cloud-platforms/gcp/composer-use-cases.md)

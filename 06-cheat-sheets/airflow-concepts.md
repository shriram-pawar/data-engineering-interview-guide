# Airflow Concepts — Cheat Sheet (Airflow 3)

Checked against the Apache Airflow 3.x docs in November 2026. Cloud Composer (now Managed Service for Apache Airflow) runs the same Airflow. Check the [Composer versions list](https://cloud.google.com/composer/docs/composer-versions) for which Airflow versions your environment supports. Run Airflow locally with the [Docker practice guide](../07-practice-environments/airflow-local.md).

## Core terms

| Term | Meaning |
|---|---|
| **DAG** | A workflow: tasks plus their dependencies, with a schedule |
| **Task** | One unit of work in a DAG (an operator, a `@task` function or a sensor) |
| **Operator** | Template for a task (`BashOperator`, `BigQueryInsertJobOperator`, `DatabricksRunNowOperator`) |
| **Sensor** | Task that waits for something (a file, a partition, another DAG) |
| **DAG run** | One execution of a DAG, for one data interval |
| **Task instance** | One task in one DAG run, with a state (`queued`, `running`, `success`, `failed`, `up_for_retry`, `skipped`, `deferred`) |
| **Asset** (formerly *Dataset*) | A named piece of data (table, file). Tasks declare that they update it; other DAGs can be scheduled on it |
| **XCom** | Small values passed between tasks (return values of `@task` functions). Not for large data |
| **Connection / Variable** | Stored credentials and settings, ideally from a secrets backend (Secret Manager, Key Vault) |
| **Pool** | Limit on how many tasks of a kind run at once (for example, 5 slots for one API) |

## Architecture (Airflow 3)

| Component | Job |
|---|---|
| **Scheduler** | Creates DAG runs and queues tasks whose dependencies are met |
| **DAG processor** | Parses DAG files (a separate service in Airflow 3) |
| **API server** | Serves the UI and the REST API (`airflow api-server`; replaces `airflow webserver`) |
| **Executor** | How tasks run: `LocalExecutor`, `CeleryExecutor`, `KubernetesExecutor`; several can be combined |
| **Workers** | Run tasks. In Airflow 3 they talk to the API server through the **Task Execution API**, not to the metadata database directly |
| **Triggerer** | Runs **deferrable** waits (async), so waiting tasks don't hold a worker slot |
| **Metadata database** | PostgreSQL or MySQL: DAG runs, task states, connections |

## What changed in Airflow 3 (common interview topic)

- **Task SDK:** DAG authors import from `airflow.sdk` (`dag`, `task`, `Asset`, `TaskGroup`, …).
- **DAG versioning:** the UI shows which version of the DAG code each run used.
- **Backfills** run through the scheduler and can be started from the UI, API or CLI (`airflow backfill create`).
- **Assets** replace Datasets, with `@asset` decorators and asset-aware scheduling.
- **New React UI**, and REST API **v2** (`/api/v2`).
- **Removed:** `schedule_interval` and `timetable` arguments (use `schedule`), `execution_date` (use `logical_date`), SubDAGs (use TaskGroups), SLAs (later 3.x releases add Deadline Alerts), direct database access from task code.
- **`catchup` defaults to `False`.**

## A TaskFlow DAG

```python
from datetime import datetime, timedelta

from airflow.sdk import dag, task, Asset

orders_table = Asset("bigquery://my-project/freshcart/orders")


@dag(
    schedule="0 6 * * *",                       # cron, "@daily", timedelta, an Asset, or None
    start_date=datetime(2026, 1, 1),
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    max_active_runs=1,
    tags=["freshcart"],
)
def load_orders():
    @task
    def extract(ds=None):                       # ds = logical date as YYYY-MM-DD
        return f"gs://my-bucket/orders/{ds}/"

    @task
    def validate(path: str) -> str:
        if not path.endswith("/"):
            raise ValueError("unexpected path")
        return path

    @task(outlets=[orders_table])               # marks the asset as updated on success
    def load(path: str):
        print(f"loading {path}")

    load(validate(extract()))


load_orders()
```

A downstream DAG that runs whenever the asset is updated:

```python
from airflow.sdk import dag, task, Asset


@dag(schedule=[Asset("bigquery://my-project/freshcart/orders")], catchup=False)
def refresh_reports():
    @task
    def build():
        print("rebuilding reports")

    build()


refresh_reports()
```

## Scheduling and dates

| Concept | Meaning |
|---|---|
| `start_date` | Earliest data interval; use a fixed date, never `datetime.now()` |
| **Data interval** | The period a run processes (`data_interval_start` → `data_interval_end`) |
| `logical_date` | Start of the data interval for scheduled runs. A daily run for 1 March starts **after** 1 March ends |
| `catchup` | Create runs for past intervals since `start_date` (default `False` in Airflow 3) |
| Backfill | Deliberately run past intervals: UI, or `airflow backfill create --dag-id d --from-date … --to-date …` |
| Templating | `{{ ds }}`, `{{ data_interval_start }}`, `{{ params.x }}` in operator fields |

> **Airflow 3 note:** the table above describes `CronDataIntervalTimetable`. In Airflow 3, a plain cron string (`"@daily"`, `"0 6 * * *"`) uses `CronTriggerTimetable` by default (`[scheduler] create_cron_data_intervals = False`). The logical date is then the run time, `data_interval_start` equals `data_interval_end`, and `{{ ds }}` is the run's own date, not the day before. To process the previous day, pass `schedule=CronDataIntervalTimetable("0 6 * * *", timezone="UTC")` or use `{{ macros.ds_add(ds, -1) }}`. See [Q28 in the Airflow question bank](../04-question-bank/gcp/airflow-composer-interview-qa.md#q28-how-would-you-move-an-airflow-2-dag-to-airflow-3).

Make tasks **idempotent**: a run for a given interval should overwrite exactly that interval's data, so retries and backfills are safe.

## Dependencies and control flow

```python
extract >> transform >> [load_a, load_b]       # fan out
[load_a, load_b] >> notify                      # fan in

@task.branch
def choose(rows: int):
    return "full_load" if rows > 1_000_000 else "incremental_load"   # task_id(s) to run

@task.short_circuit
def has_new_files(n: int):
    return n > 0                                # False skips everything downstream

# Dynamic task mapping: one task instance per input, decided at run time
@task
def process(table: str): ...
process.expand(table=["orders", "customers", "products"])
```

**Trigger rules** (`trigger_rule=`): `all_success` (default), `all_done` (cleanup tasks), `one_failed` (alerts), `none_failed` (after branches), `all_skipped`, `always`.

**TaskGroup** groups tasks visually and by ID prefix (`with TaskGroup("staging"):`).

## Sensors and deferrable operators

- Classic sensors poll in `poke` mode (holds a worker slot) or `reschedule` mode (frees the slot between checks).
- **Deferrable** operators and sensors (`deferrable=True`) hand the wait to the **triggerer**. This is the best option for long waits.
- Always set `timeout`, and `poke_interval` or `mode`, on sensors so a missing file doesn't block forever.

## Reliability checklist

- `retries`, `retry_delay` and `retry_exponential_backoff` in `default_args`.
- `execution_timeout` on every task. `dagrun_timeout` on the DAG.
- `on_failure_callback` for alerts (Slack, email, PagerDuty).
- `max_active_runs` and `max_active_tasks`, plus **pools** to protect source systems.
- No heavy work at the top level of the DAG file. It runs on **every parse**.
- Secrets come from a **secrets backend**, not Variables in plain text.
- Keep XComs small. Pass paths or table names, not data.

## Common operators for this guide's stacks

| Need | Operator (provider package) |
|---|---|
| Run BigQuery SQL | `BigQueryInsertJobOperator` (`apache-airflow-providers-google`) |
| Load GCS → BigQuery | `GCSToBigQueryOperator` |
| Wait for a GCS file | `GCSObjectExistenceSensor` (supports `deferrable=True`) |
| Dataflow / Dataproc | `DataflowStartFlexTemplateOperator`, `DataprocSubmitJobOperator` |
| Trigger a Databricks job | `DatabricksRunNowOperator` (`apache-airflow-providers-databricks`) |
| Run Databricks tasks as one job | `DatabricksWorkflowTaskGroup` |
| Shell / Python | `BashOperator`, `@task` |

**Related:** [Airflow and Composer questions](../04-question-bank/gcp/airflow-composer-interview-qa.md) · [Run Airflow locally](../07-practice-environments/airflow-local.md)

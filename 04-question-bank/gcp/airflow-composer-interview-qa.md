# Airflow / Cloud Composer — Interview Question Bank

> Format: Question · Answer · Follow-ups · Difficulty

---

### Q1: What is a DAG in Airflow?

**Moved:** this question was asked in real interviews, so its answer now lives in [`real-world-asked/gcp.md`](../real-world-asked/gcp.md).

---

### Q2: Operators vs Sensors vs Hooks — what's the difference?

**Answer:**
- **Operator**: defines a single unit of work (a task) — e.g. `PythonOperator`, `BashOperator`, `BigQueryInsertJobOperator`.
- **Sensor**: a special operator that waits/polls for a condition to become true before letting downstream tasks run (e.g. `GCSObjectExistenceSensor` waits for a file to land).
- **Hook**: a reusable interface for connecting to an external system (DB, GCS, BigQuery, API) — operators use hooks internally to do the actual work; you can also use hooks directly inside a `PythonOperator` for custom logic.

**Follow-ups:**
- Give an example of a hook used inside a custom operator.
- When would you write a custom operator?

**Difficulty:** Easy

---

### Q3: What are XComs, and what are their limitations?

**Moved:** this question was asked in real interviews, so its answer now lives in [`real-world-asked/gcp.md`](../real-world-asked/gcp.md).

---

### Q4: Explain `schedule_interval`, `catchup`, and backfilling.

**Moved:** this question was asked in real interviews, so its answer now lives in [`real-world-asked/gcp.md`](../real-world-asked/gcp.md).

---

### Q5: What does "the DAG run's logical/execution date is the *start* of the interval, not when it actually runs" mean, and why does it confuse people?

**Answer:**
Airflow schedules are interval-based: a DAG with `schedule_interval="@daily"` and `execution_date=2024-01-01` represents the data *for* Jan 1, but Airflow actually kicks it off at the **end** of that interval — i.e., at midnight Jan 2 (after the full day's data exists). This trips people up because the run "labeled" Jan 1 doesn't fire until Jan 2. (Airflow 2.2+ also introduced the clearer `logical_date`/`data_interval_start`/`data_interval_end` naming to reduce this confusion.)

**Airflow 3 note:** this describes interval-based schedules (`CronDataIntervalTimetable`). In Airflow 3, a plain cron string uses `CronTriggerTimetable` by default: the run labeled Jan 2 fires at midnight on Jan 2, `data_interval_start` equals `data_interval_end`, and `{{ ds }}` is the run's own date, not the previous day. See [Q28](#q28-how-would-you-move-an-airflow-2-dag-to-airflow-3) for how to keep the Airflow 2 behavior.

**Follow-ups:**
- What is `data_interval_start` versus `logical_date`?
- How would you query yesterday's partition using templates?

**Difficulty:** Medium

---

### Q6: What are trigger rules, and give an example use case.

**Moved:** this question was asked in real interviews, so its answer now lives in [`real-world-asked/gcp.md`](../real-world-asked/gcp.md).

---

### Q7: What executors does Airflow support, and which does Cloud Composer use?

**Answer:**
- **SequentialExecutor**: runs one task at a time, no parallelism — dev/testing only.
- **LocalExecutor**: parallel tasks on a single machine.
- **CeleryExecutor**: distributes tasks across a pool of worker machines via a message broker (Redis/RabbitMQ).
- **KubernetesExecutor**: launches each task in its own Kubernetes pod, scaling workers dynamically.
- **CeleryKubernetesExecutor**: hybrid — most tasks via Celery workers, specific tasks routed to their own pod.
Cloud Composer (now Managed Service for Apache Airflow) (both Composer 1 and Composer 2, which runs on GKE) uses **CeleryExecutor** or **KubernetesExecutor** depending on version/configuration; Composer 2 environments commonly default to CeleryExecutor with the option to route tasks to KubernetesExecutor via `KubernetesPodOperator`.

**Follow-ups:**
- What are the trade-offs between Celery and Kubernetes executors?
- Why isn't `SequentialExecutor` used in production?

**Difficulty:** Medium

---

### Q8: How is Cloud Composer's architecture different from a self-managed Airflow install?

**Answer:**
Composer (now Managed Service for Apache Airflow) is a managed Airflow service on GCP that runs on top of **GKE (Google Kubernetes Engine)**. Google manages the Airflow webserver, scheduler, and worker infrastructure, scaling, and upgrades. DAG files live in a **Cloud Storage bucket** (`gs://<bucket>/dags/`) that's automatically synced into the environment; logs go to Cloud Logging; metadata DB is a managed Cloud SQL instance. You mainly interact with it via the Airflow UI, `gcloud composer` CLI, and the GCS bucket for deploying DAGs — you don't manage the underlying servers/executors directly.

**Follow-ups:**
- Which GCP resources make up a Composer environment?
- How do Composer 2 and Composer 3 differ?

**Difficulty:** Medium

---

### Q9: How do Airflow Variables and Connections work, and how are they managed in Composer?

**Answer:**
- **Variables**: key-value config values (e.g., a bucket name, a threshold) accessible via `Variable.get("key")` — avoid hardcoding environment-specific values in DAG code.
- **Connections**: store credentials/connection info for external systems (DB, GCP, API) accessed via hooks/operators by a `conn_id`.
Both can be set via the Airflow UI, CLI, environment variables, or (recommended for production) backed by **Secret Manager** in Composer, so secrets aren't sitting in the Airflow metadata DB in plaintext.

**Follow-ups:**
- Why should you avoid reading Variables at the top level of a DAG file?
- How do you use Secret Manager as a secrets backend?

**Difficulty:** Easy

---

### Q10: How would you implement branching logic in a DAG?

**Answer:**
```python
from airflow.operators.python import BranchPythonOperator

def choose_branch(**context):
    if context["ti"].xcom_pull(task_ids="check_data") > 0:
        return "process_data"
    return "skip_processing"

branch = BranchPythonOperator(task_id="branch", python_callable=choose_branch)
branch >> [process_data, skip_processing]
```
`BranchPythonOperator` returns the `task_id` (or list of ids) that should run next; Airflow automatically skips the other downstream paths.

**Follow-ups:**
- What happens to the tasks on the branch that isn't chosen?
- Which trigger rule should the join task after a branch use?

**Difficulty:** Easy

---

### Q11: What's the difference between a sensor in `poke` mode vs `reschedule` mode?

**Answer:**
- **`poke`** (default): the sensor's worker slot stays occupied the entire time it's waiting, repeatedly checking on an interval — wasteful if the wait is long.
- **`reschedule`**: the sensor releases its worker slot between checks and reschedules itself, freeing up resources for other tasks while waiting — much better for sensors with long/unpredictable wait times (e.g., waiting hours for a file).
Even better for very long waits: **deferrable operators/sensors** (`deferrable=True`, using triggers), which don't occupy a worker slot at all while waiting — the check runs in a lightweight triggerer process.

**Follow-ups:**
- Why does `poke` mode waste worker slots?
- What are deferrable operators, and how do they improve on `reschedule`?

**Difficulty:** Medium

---

### Q12: How do you make a DAG dynamic (e.g., generate tasks based on a list of tables to load)?

**Answer:**
```python
tables = ["orders", "customers", "products"]

with DAG("dynamic_load", ...) as dag:
    for table in tables:
        PythonOperator(
            task_id=f"load_{table}",
            python_callable=load_table,
            op_kwargs={"table": table},
        )
```
For more complex, data-driven fan-out (unknown at DAG-parse time), Airflow 2.3+ supports **dynamic task mapping** (`.expand()`), which creates task instances at runtime based on upstream output.
```python
@task
def get_tables():
    return ["orders", "customers", "products"]

@task
def load(table):
    ...

load.expand(table=get_tables())
```

**Follow-ups:**
- What's dynamic task mapping (`.expand()`)?
- What are the risks of generating DAGs from an external config at parse time?

**Difficulty:** Medium

---

### Q13: What are TaskGroups and why use them?

**Answer:**
`TaskGroup` visually and logically groups related tasks in the Airflow UI graph view (collapsible), without adding an actual execution dependency layer the way a SubDAG does. Preferred over the now-deprecated SubDAGOperator, which had its own scheduler overhead/deadlock issues.
```python
from airflow.utils.task_group import TaskGroup

with TaskGroup("extract_group") as extract_group:
    extract_orders = PythonOperator(...)
    extract_customers = PythonOperator(...)
```

**Follow-ups:**
- How do TaskGroups differ from SubDAGs?
- Can you set dependencies on a whole TaskGroup?

**Difficulty:** Easy

---

### Q14: How do retries and SLAs work in Airflow?

**Moved:** this question was asked in real interviews, so its answer now lives in [`real-world-asked/gcp.md`](../real-world-asked/gcp.md).

---

### Q15: What are best practices for writing production-quality DAGs?

**Answer:**
- Keep DAG files lightweight — avoid heavy computation or network calls at the top level (outside task functions), since the scheduler re-parses every DAG file periodically.
- Make tasks **idempotent** (safe to re-run/retry without duplicating results) — e.g., overwrite/upsert a partition rather than blindly appending.
- Push actual data through GCS/BigQuery/etc., not through XCom.
- Use `catchup=False` unless you specifically need historical backfill behavior.
- Set sensible `retries`, alerting (`on_failure_callback`, SLAs), and timeouts.
- Parameterize environment-specific values via Airflow Variables/Connections, not hardcoded in DAG code.
- Version-control DAGs and use CI/CD to deploy to the Composer GCS bucket rather than editing directly.

**Follow-ups:**
- Why must tasks be idempotent?
- Why should heavy logic be kept out of top-level DAG code?

**Difficulty:** Medium

---

### Q16: How would you monitor and alert on DAG failures in Composer?

**Answer:**
- Airflow's own `on_failure_callback` / `on_success_callback` at the task or DAG level (e.g., posting to Slack, PagerDuty).
- Composer integrates with **Cloud Monitoring** and **Cloud Logging** — you can set up alerting policies on scheduler health, task failure counts, and DAG-level metrics.
- Email alerts via `email_on_failure=True` with an SMTP connection configured.
- For SLA misses, Airflow's built-in SLA-miss alert / callback.

**Follow-ups:**
- How would you send failures to Slack?
- Which Cloud Monitoring metrics would you alert on?

**Difficulty:** Medium

---

### Q17: What is a `KubernetesPodOperator`, and when would you reach for it in Composer?

**Answer:**
It launches a task as its own Kubernetes Pod (running any container image) inside the GKE cluster, rather than running Python code directly on an Airflow worker. Useful when:
- The task needs dependencies/libraries that conflict with Airflow's own environment.
- You want strong isolation and custom resource limits per task.
- The logic is already packaged as a container (e.g., a Spark job runner, a custom ML training script).

**Follow-ups:**
- How does it isolate dependencies compared with `PythonOperator`?
- What resource settings do you need to configure on the pod?

**Difficulty:** Medium

---

### Q18: What happens if two tasks in a DAG try to write to the same output at the same time due to a rerun — how do you avoid this?

**Answer:**
This is why **idempotency** matters: design tasks so reruns produce the same end state rather than corrupting/duplicating data — e.g., write to a temp/staging location then atomically swap/overwrite the final partition, use `MERGE`/upsert semantics into BigQuery instead of blind `INSERT`, or partition output by execution date so a rerun only affects that partition. Airflow also lets you control concurrency (`max_active_runs`, `depends_on_past`) to prevent overlapping runs of the same DAG from stepping on each other.

**Follow-ups:**
- How do you make writes idempotent, e.g. overwriting a partition?
- How do you limit concurrency with `max_active_runs` or pools?

**Difficulty:** Hard

---

### Q19: `depends_on_past` and `wait_for_downstream` — what do they do?

**Answer:**
- **`depends_on_past=True`**: a task instance will only run if the *same task* succeeded in the *previous* DAG run — useful for strictly sequential daily processing where each day depends on the prior day's state.
- **`wait_for_downstream=True`**: a task won't run until its own downstream tasks from the *previous* run have also succeeded — a stricter variant ensuring the whole pipeline is "caught up" before starting the next run.

**Follow-ups:**
- When can `depends_on_past` block a DAG indefinitely?
- How do you unblock a run stuck because of `depends_on_past`?

**Difficulty:** Medium

---

### Q20: Composer environment sizing — what levers do you have if a Composer environment is under heavy load or scheduling is slow?

**Answer:**
- Increase **worker count/size** (or configure autoscaling ranges in Composer 2's environment size settings: small/medium/large, or custom worker min/max).
- Increase **scheduler count/resources** — a busy DAG parse load or many concurrent DAG runs can bottleneck the scheduler itself.
- Reduce DAG-parsing overhead (fewer/lighter top-level DAG files, fewer total DAGs if extreme).
- Tune `parallelism`, `dag_concurrency`/`max_active_tasks_per_dag`, and `max_active_runs` to match actual available worker capacity.
- Offload heavy compute to external services (Dataflow, Dataproc, BigQuery) triggered *from* Airflow rather than running the compute inside Airflow workers themselves — Airflow should orchestrate, not do heavy lifting.

**Follow-ups:**
- How do DAG parse time and the number of DAG files affect scheduling?
- Which Composer worker and scheduler settings would you scale first?

**Difficulty:** Hard

---

### Q21: Explain Airflow's architecture.

**Answer:**
```mermaid
flowchart LR
    DAGS[(DAG folder)] --> SCH[Scheduler]
    DAGS --> WS[Web server / UI]
    SCH -->|queues tasks| EX[Executor]
    EX --> Q[[Queue]]
    Q --> W1[Worker 1]
    Q --> W2[Worker N]
    SCH <--> DB[(Metadata database)]
    W1 --> DB
    W2 --> DB
    WS <--> DB
```

- **DAG folder:** Python files defining DAGs. In Composer, this is the environment's `dags/` folder in Cloud Storage.
- **Scheduler:** parses DAGs, decides which task instances are ready (schedule and dependencies), and hands them to the executor.
- **Executor:** decides *how* tasks run (Local, Celery, Kubernetes). With Celery, tasks go onto a **queue**.
- **Workers:** execute the tasks and report state.
- **Metadata database:** stores DAG runs, task states, XComs, connections and variables.
- **Web server:** the UI for monitoring, triggering and inspecting logs.
- (Airflow 2+) **Triggerer:** runs deferrable operators asynchronously.

**Follow-ups:**
- What happens to running tasks if the scheduler restarts?
- Why does heavy top-level code in DAG files slow down the whole environment?

**Difficulty:** Easy

---

### Q22: Cloud Composer vs Cloud Scheduler: when do you use each?

**Answer:**
| | Cloud Scheduler | Cloud Composer |
|---|---|---|
| What it is | Managed cron | Managed Apache Airflow |
| Triggers | HTTP, Pub/Sub, App Engine targets on a schedule | Full workflows (DAGs) |
| Dependencies between steps | None | Yes, with branching, sensors and cross-DAG links |
| Retries, backfills, history, UI | Basic retry only | Rich retries, backfills, run history and UI |
| Cost | Cents per job | An always-on environment (hundreds of dollars a month and up) |

Use **Cloud Scheduler** for a single scheduled call (e.g. trigger a Cloud Run job nightly). Use **Composer** when you have multi-step pipelines with dependencies, retries, SLAs and backfills.

**Follow-ups:**
- What other lightweight orchestration options does GCP have (Workflows)?
- How would you trigger a Composer DAG from Cloud Scheduler?

**Difficulty:** Easy

---

### Q23: How do you create dependencies between different DAGs?

**Answer:**
- **`ExternalTaskSensor`** (pull): the downstream DAG waits for a task or DAG in another DAG to succeed. The logical dates must line up, or you set `execution_delta` / `execution_date_fn`. Use `mode="reschedule"` or deferrable mode so it doesn't hold a worker slot.
- **`TriggerDagRunOperator`** (push): the upstream DAG triggers the downstream DAG when it finishes, optionally passing `conf`.
- **Data-aware scheduling** (Airflow 2.4+ Datasets, called Assets in Airflow 3): the upstream task declares it updates a dataset, and the downstream DAG is scheduled on that dataset instead of a time.

Prefer data-aware scheduling or `TriggerDagRunOperator` for new designs. Sensors that depend on matching schedules are fragile.

**Follow-ups:**
- What goes wrong with `ExternalTaskSensor` when the two DAGs have different schedules?
- How would you pass a run date from the upstream DAG to the downstream one?

**Difficulty:** Medium

---

### Q24: You have three upstream jobs, and a fourth job must run only if all three succeed. How do you implement this?

**Answer:**
Within one DAG, set all three as upstream of the fourth task. The default trigger rule `all_success` already means "run only when every upstream task succeeded":

```python
[job_a, job_b, job_c] >> job_d          # job_d uses trigger_rule="all_success" (default)
```

If the three jobs live in **different DAGs**, either:
- put three `ExternalTaskSensor`s (or a dataset with three producers) before `job_d`, or
- have the jobs update **Datasets** and schedule the fourth DAG on all three: `schedule=[ds_a, ds_b, ds_c]` runs only after each has been updated.

Add a `timeout` on sensors and an alert, so a missing upstream doesn't silently stall the pipeline.

**Follow-ups:**
- How would you run `job_d` if at least one upstream succeeded (`one_success`)?
- How would you always run a cleanup task regardless of failures (`all_done`)?

**Difficulty:** Easy

---

### Q25: How do you write a custom operator in Airflow?

**Answer:**
Subclass `BaseOperator`, accept parameters in `__init__`, and put the work in `execute(context)`:

```python
from airflow.models import BaseOperator

class RowCountCheckOperator(BaseOperator):
    template_fields = ("table",)          # allows Jinja such as {{ ds }} in the table name

    def __init__(self, table: str, min_rows: int, **kwargs):
        super().__init__(**kwargs)
        self.table = table
        self.min_rows = min_rows

    def execute(self, context):
        from airflow.providers.google.cloud.hooks.bigquery import BigQueryHook
        rows = BigQueryHook(use_legacy_sql=False).get_first(f"SELECT COUNT(*) FROM `{self.table}`")[0]
        self.log.info("Table %s has %s rows", self.table, rows)
        if rows < self.min_rows:
            raise ValueError(f"{self.table}: expected at least {self.min_rows} rows, got {rows}")
        return rows                       # pushed to XCom
```

Notes: use **hooks** for connections; keep imports of heavy libraries inside `execute`; the old `@apply_defaults` decorator isn't needed since Airflow 2.0.

**Follow-ups:**
- How would you package a custom operator for Cloud Composer (plugins vs PyPI package)?
- When would you write a custom hook as well?

**Difficulty:** Medium

---

### Q26: How do you generate many similar DAGs without copying code?

**Answer:**
Use a **DAG factory**: loop over a config and create one DAG per entry, registering each at module level.

```python
from datetime import datetime
from airflow import DAG
from airflow.operators.empty import EmptyOperator

SOURCES = ["orders", "customers", "payments"]          # or load from a YAML file next to the DAG

for source in SOURCES:
    with DAG(
        dag_id=f"{source}_daily_load",
        start_date=datetime(2024, 1, 1),
        schedule="@daily",
        catchup=False,
        tags=["generated"],
    ) as dag:
        EmptyOperator(task_id="extract") >> EmptyOperator(task_id="load")
    globals()[dag.dag_id] = dag                           # make each DAG discoverable
```

Things to watch:
- **Unique `dag_id`s.**
- **Read config from a local file, not from an API or database at parse time.** The scheduler re-parses files frequently.
- Keep the generated count reasonable, since parse time grows with it.
- Consider **dynamic task mapping** instead when you need many tasks in one DAG rather than many DAGs.

**Follow-ups:**
- What's the difference between generating DAGs and dynamic task mapping (`.expand()`)?
- How would you remove a generated DAG cleanly?

**Difficulty:** Medium

---

### Q27: How do you run a Dataflow job from Cloud Composer?

**Answer:**
Use the Google provider operators:
- **`DataflowStartFlexTemplateOperator`**: launch a Flex Template (recommended for new pipelines).
- **`DataflowTemplatedJobStartOperator`**: launch a classic template.
- **`BeamRunPythonPipelineOperator`** / `BeamRunJavaPipelineOperator`: run pipeline code directly with `runner="DataflowRunner"`.

```python
from airflow.providers.google.cloud.operators.dataflow import DataflowStartFlexTemplateOperator

run_pipeline = DataflowStartFlexTemplateOperator(
    task_id="run_pipeline",
    project_id="my-project",
    location="us-central1",
    body={"launchParameter": {
        "jobName": "orders-{{ ds_nodash }}",
        "containerSpecGcsPath": "gs://my-bucket/templates/orders.json",
        "parameters": {"input": "gs://my-bucket/raw/{{ ds }}/*.csv"},
    }},
)
```

Pass the run date through templated parameters, so reruns and backfills process the right partition.

**Follow-ups:**
- Should the Composer task wait for the Dataflow job to finish? What are the trade-offs?
- How would you handle a Dataflow job that is still running when the DAG retries?

**Difficulty:** Medium

---

### Q28: How would you move an Airflow 2 DAG to Airflow 3?

**Answer:**
For the list of what changed, see the [Airflow cheat sheet](../../06-cheat-sheets/airflow-concepts.md#what-changed-in-airflow-3-common-interview-topic). The migration itself:

1. **Get onto the latest Airflow 2 (2.11) first** and clear its deprecation warnings.
2. **Run the linter rules for Airflow 3:** `ruff check dags/ --select AIR3` flags removed and moved names, and `ruff check --fix` rewrites many of them.
3. **Fix the usual breakages by hand:**

   | Airflow 2 | Airflow 3 |
   |---|---|
   | `schedule_interval=` | `schedule=` |
   | `{{ execution_date }}`, `{{ next_ds }}`, `{{ prev_ds }}` | `{{ logical_date }}`, `{{ data_interval_start }}`, `{{ data_interval_end }}` |
   | `from airflow.decorators import dag, task` | `from airflow.sdk import dag, task` |
   | `from airflow.operators.bash import BashOperator` | `from airflow.providers.standard.operators.bash import BashOperator` |
   | `Dataset` | `Asset` |
   | SubDAGs | TaskGroups |
   | `sla=` and `sla_miss_callback` | Deadline Alerts |
   | Tasks querying the metadata DB (`settings.Session`) | The REST API or Task SDK methods |

4. **Check behavior that changed silently:**
   - `catchup` now defaults to `False`.
   - **Cron schedules no longer create data intervals by default** (`[scheduler] create_cron_data_intervals = False`). A cron string now means `CronTriggerTimetable`: the logical date is the run time, and `data_interval_start` equals `data_interval_end`. A daily DAG that loaded `{{ ds }}` as "yesterday" now gets today's date. Pass `schedule=CronDataIntervalTimetable("0 3 * * *", timezone="UTC")` (or change the setting) to keep Airflow 2 behavior.
   - Asset-triggered or manual runs can have no `logical_date`, so templates that assume one will fail.
5. **Test** every DAG with `dag.test()` or `airflow dags test` in an Airflow 3 environment before cutover.

On **Managed Service for Apache Airflow** (formerly Cloud Composer), an Airflow 2 environment can't be upgraded to Airflow 3 in place. Create a new Airflow 3 environment, move variables, connections and DAGs, run both side by side, then switch over.

**Follow-ups:**
- Why does Airflow 3 stop tasks from talking to the metadata database directly?
- How would you roll back if a migrated DAG misbehaves after cutover?

**Difficulty:** Medium

---

### Q29: What is asset-aware scheduling in Airflow 3, and when do you use it instead of a time schedule?

**Answer:**
An **asset** is a named piece of data, such as a table or a file path. A producer task lists the asset in its `outlets`. When the task succeeds, Airflow records an **asset event**, and any DAG scheduled on that asset is queued.

```python
from airflow.sdk import Asset, dag, task

orders = Asset("bigquery://my-project/freshcart/orders")
customers = Asset("bigquery://my-project/freshcart/customers")


@dag(schedule=(orders & customers), catchup=False)   # run once both have new events
def build_customer_mart():
    @task
    def build():
        ...

    build()


build_customer_mart()
```

- Combine assets with `&` (all) and `|` (any), or mix with time using `AssetOrTimeSchedule`.
- The `@asset` decorator defines a one-task DAG that produces an asset, which is handy for simple "build this table" jobs.
- Producers can attach metadata to the event (`Metadata(asset, {"row_count": 1200})`), and consumers can read it from `triggering_asset_events`.

Use assets when a DAG should run **because its input data changed**, not at a guessed time. It replaces fragile `ExternalTaskSensor` chains where producer and consumer schedules must line up.

Limits: the asset is just a name to Airflow. It doesn't check the table really changed, and an update made outside Airflow isn't seen unless you post an asset event through the API or use an asset watcher.

**Follow-ups:**
- What happens if the producer updates the asset three times before the consumer runs?
- How do asset aliases help when the table name is only known at runtime?

**Difficulty:** Medium

---

### Q30: How can an Airflow 3 DAG start from an external event, such as a Pub/Sub message, without a sensor?

**Answer:**
Use **event-driven scheduling**: attach an `AssetWatcher` to an asset. The watcher wraps an event trigger that the **triggerer** runs continuously. When a message arrives, Airflow creates an asset event, and DAGs scheduled on that asset are queued.

```python
from airflow.providers.common.messaging.triggers.msg_queue import MessageQueueTrigger
from airflow.sdk import Asset, AssetWatcher, dag, task

trigger = MessageQueueTrigger(
    scheme="google+pubsub",
    project_id="my-project",
    subscription="landing-file-events",
    max_messages=10,
    ack_messages=True,
    gcp_conn_id="google_cloud_default",
    return_immediately=False,           # avoids the deprecated pull option
)
landing_files = Asset("landing_file_events", watchers=[AssetWatcher(name="pubsub_watcher", trigger=trigger)])


@dag(schedule=[landing_files])
def process_landing_file():
    @task
    def handle(**context):
        for event in context["triggering_asset_events"][landing_files]:
            print(event.extra)          # message details

    handle()


process_landing_file()
```

Compared with a sensor, nothing holds a worker slot while waiting, and there's no polling schedule to tune. Each message can start a run quickly. The `google+pubsub` scheme needs the Google and common-messaging provider packages. Other backends include Kafka, Amazon SQS and Azure Service Bus, through the same `MessageQueueTrigger`.

Things to watch: high message volume creates many runs (batch events upstream, or set `max_active_runs`), and the triggerer must stay healthy because it does the listening.

**Follow-ups:**
- Why must the watcher's trigger be an event trigger rather than any deferrable trigger?
- How would you push events into Airflow from a system that can only call an HTTP API?

**Difficulty:** Hard

---

### Q31: What is DAG versioning in Airflow 3, and what does it change for running DAG runs?

**Answer:**
Airflow 3 keeps a **version of each DAG's structure** every time it changes. The UI shows which version each run used, so the graph and code for an old run look the way they did when it ran, not like today's file.

Where the code comes from is set by a **DAG bundle**:
- **Versioned bundles** (for example `GitDagBundle`, pinned to a commit): a run uses the **same code version from start to finish**, even if someone deploys mid-run. Clearing an old task can rerun it on its original version or on the latest one.
- **Non-versioned bundles** (`LocalDagBundle`, a plain DAGs folder like a bucket synced into the environment): history of the DAG's structure is still kept, but tasks run whatever code is on disk when they start.

Why interviewers ask: in Airflow 2, deploying a change while a long run was in progress could mix old and new task code in one run, and the UI showed only the latest graph. Versioning makes runs reproducible and auditing easier.

**Follow-ups:**
- When would you rerun a failed task on the latest version instead of the original one?
- How would you set up a Git DAG bundle with several repositories?

**Difficulty:** Medium

---

### Q32: How do backfills work in Airflow 3?

**Answer:**
Backfills are now run by the **scheduler** (in Airflow 2 the CLI command ran them in your terminal session). You can start one from the UI, the REST API or the CLI, and it shows up with its runs in the UI.

```bash
airflow backfill create --dag-id load_orders \
  --from-date 2026-11-01 --to-date 2026-11-30 \
  --reprocess-behavior failed \
  --max-active-runs 3 \
  --dry-run                      # list the dates first, then rerun without it
```

| Option | Meaning |
|---|---|
| `--reprocess-behavior none` (default) | Only create runs for dates that have no run yet |
| `failed` | Also rerun dates whose run failed |
| `completed` | Rerun every date in the range |
| `--max-active-runs` | Concurrency for this backfill, separate from the DAG's own `max_active_runs` |
| `--run-backwards` | Newest date first, so recent data is fixed sooner |

For the general approach to reprocessing history, see [ETL concepts Q14](../data-warehousing/etl-concepts-interview-qa.md). A backfill is only safe if each run is **idempotent**: a run for a date must replace that date's data (overwrite a partition, or `MERGE` on a key), not append to it. Flag names changed between 3.x releases, so check `airflow backfill create --help` on your version.

**Follow-ups:**
- How do you stop a backfill from overloading the source database?
- What's the difference between a backfill and `catchup=True`?

**Difficulty:** Medium

---

### Q33: What is human-in-the-loop in Airflow, and when would you use it in a data pipeline?

**Answer:**
Since Airflow 3.1, **human-in-the-loop (HITL) operators** pause a task until a person responds in the Airflow UI or through the API. While waiting, the task is **deferred**, so it doesn't hold a worker slot. They're in the standard provider (`airflow.providers.standard.operators.hitl`):

| Operator | What the person does |
|---|---|
| `ApprovalOperator` | Approves or rejects. Reject skips downstream tasks |
| `HITLBranchOperator` | Picks which downstream branch runs |
| `HITLEntryOperator` | Fills in a form (parameters) used by later tasks |
| `HITLOperator` | General version with your own options |

```python
from datetime import timedelta
from airflow.providers.standard.operators.hitl import ApprovalOperator

approve_publish = ApprovalOperator(
    task_id="approve_publish",
    subject="Publish the November revenue numbers?",
    body="Row count and totals are in the validation task's logs.",
    response_timeout=timedelta(hours=8),
)
validate >> approve_publish >> publish_to_finance
```

Good uses: approving a destructive or one-off step (dropping old data, a large backfill), signing off figures before they go to finance or regulators, and reviewing data-quality warnings that aren't clear failures.

Keep it rare. Every approval step adds delay and needs an owner, so set `response_timeout` and decide what happens when nobody responds.

**Follow-ups:**
- What would you do when the reviewer doesn't respond before the timeout?
- How would you notify the reviewer that a decision is waiting?

**Difficulty:** Easy

---

### Q34: SLAs were removed in Airflow 3. How do you alert when a DAG run is late?

**Answer:**
Use **Deadline Alerts**. (Retries and Airflow 2 SLAs are covered in [Q25 in real-world-asked](../real-world-asked/gcp.md).) A deadline is a reference time plus an interval. If the run hasn't finished by then, Airflow calls your callback.

```python
from datetime import datetime, timedelta

from airflow.sdk import AsyncCallback, DeadlineAlert, DeadlineReference, dag, task


async def page_on_call(**kwargs):
    print("load_orders is late")        # e.g. post to Slack or PagerDuty


@dag(
    schedule="0 5 * * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    deadline=DeadlineAlert(
        reference=DeadlineReference.DAGRUN_QUEUED_AT,
        interval=timedelta(hours=1),
        callback=AsyncCallback(page_on_call),
    ),
)
def load_orders():
    @task
    def load():
        ...

    load()


load_orders()
```

Reference points include when the run was queued (`DAGRUN_QUEUED_AT`), its logical date (`DAGRUN_LOGICAL_DATE`), a fixed time (`FIXED_DATETIME`), and its average runtime over recent runs (`AVERAGE_RUNTIME`).

Compared with the old SLAs, deadlines are set per DAG run rather than per task, can fire while the run is still going, and don't depend on the scheduler noticing a missed SLA. Async callbacks run in the triggerer; sync callbacks are supported from Airflow 3.2. The feature is still marked experimental, so pin your Airflow version and check the docs when upgrading.

For a **data freshness** promise ("the table is updated by 06:00"), also monitor the table itself, since a DAG can finish on time and still load nothing.

**Follow-ups:**
- Why is "queued at" a better reference than logical date for a daily DAG?
- How would you alert on the slowest task instead of the whole run?

**Difficulty:** Medium

---

### Q35: How is Cloud Composer 3 (now Managed Service for Apache Airflow, Gen 3) different from Composer 2?

**Answer:**
Google renamed Cloud Composer to **Managed Service for Apache Airflow** in 2026, and the generations are now called Gen 1, 2 and 3. The `gcloud composer` commands and APIs keep the old name.

| | Composer 2 | Composer 3 (Gen 3) |
|---|---|---|
| Where Airflow runs | A GKE Autopilot cluster **in your project** | Google-managed infrastructure; **no cluster in your project** to manage or upgrade |
| Networking | Choose VPC-native settings, IP ranges, private or public environment | Simpler: attach the environment to your VPC network, or not, and change it later |
| Pricing | Compute SKUs plus environment fees | **DCU-hours** (Data Compute Units for the resources provisioned) plus database storage |
| Upgrades | Composer and Airflow versions tied to the cluster | Auto-upgrades of the infrastructure; you pick the Airflow build |
| Airflow 3 | Not supported | Supported (Airflow 2 is still the default build) |
| DAG processor | Inside the scheduler | Separate DAG processor component you can scale |

Unchanged: DAGs still deploy to the environment's Cloud Storage bucket, and logs and metrics go to Cloud Logging and Monitoring.

Moving from Gen 2 to Gen 3 is a migration to a new environment (snapshots or a migration script), not an in-place upgrade.

**Follow-ups:**
- What would you check before migrating a private Composer 2 environment to Gen 3?
- How do you estimate the cost of a Gen 3 environment?

**Difficulty:** Medium

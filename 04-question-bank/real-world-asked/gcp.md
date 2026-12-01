# Real-World Asked: GCP

Google Cloud (BigQuery, Cloud Storage, Composer, Dataflow, …) questions reported from real data engineering interviews.

See [README.md](README.md) for the layout and contributor rules. Fields are left blank when unknown.

## Unspecified company

### Q1: Cost of `SELECT *` vs `SELECT * ... LIMIT 10` in BigQuery

In BigQuery, what's the difference between `SELECT * FROM employee` and `SELECT * FROM employee LIMIT 10` in terms of computation, data scanned and cost?

**Answer:**
BigQuery bills on-demand queries by **bytes read from the columns referenced**, not by rows returned. `LIMIT` is applied after the data is read, so on a regular (non-clustered) table both queries read every column of every row and **cost the same**; the `LIMIT` version only returns less data to the client.

| | `SELECT *` | `SELECT * ... LIMIT 10` |
|---|---|---|
| Bytes read / billed | All columns, whole table | Same: all columns, whole table |
| Rows returned | All | 10 |
| Slot time | Full scan | Roughly the same scan |

To look at sample rows cheaply:
- Use the table **Preview** tab, `bq head`, or the `tabledata.list` API: these are free.
- Select only the columns you need: cost scales with the columns referenced.
- Filter on the **partition column** (and clustered columns) so BigQuery can prune data before reading it.
- Check the dry-run estimate ("This query will process X GB") before running.

**Follow-ups:**
- Why can a `WHERE` filter on a clustered column reduce cost, while `LIMIT` doesn't?
- How would you stop analysts from running accidental full scans (`require_partition_filter`, maximum bytes billed)?

**Difficulty:** Easy

**Role:** 

**Round:** 

**Asked:**

## Deloitte

### Q2: Explain the architecture of Teradata to BigQuery migration.

**Also asked at:** TEKsystems

**Answer:**
Describe it as layers, left to right:
```mermaid
flowchart LR
    TD[(Teradata)] -->|TPT / BigQuery Migration Service agent| GCS[(Cloud Storage<br/>Avro / Parquet staging)]
    GCS -->|bq load / Data Transfer Service| STG[(BigQuery staging)]
    STG -->|SQL / stored procedures / dbt| CUR[(BigQuery curated<br/>partitioned + clustered)]
    COMP[Cloud Composer] -.orchestrates.-> GCS
    COMP -.-> STG
    COMP -.-> CUR
    VAL[Validation: counts, sums, hashes] -.-> CUR
```
- **Extraction:** parallel exports with Teradata Parallel Transporter (or the BigQuery Migration Service / Data Transfer Service for Teradata), split by table and date range.
- **Staging:** compressed Avro or Parquet files in Cloud Storage, loaded with batch load jobs into staging tables.
- **Transformation:** Teradata SQL, BTEQ and procedures translated (BigQuery SQL translator, then manual fixes) into BigQuery SQL or stored procedures, run from Composer.
- **Target:** curated tables redesigned for BigQuery (partitioning on dates, clustering on keys that replace primary indexes).
- **Orchestration and scheduling:** Cloud Composer (now Managed Service for Apache Airflow) DAGs replacing the legacy scheduler.
- **Validation and cutover:** automated reconciliation (counts, aggregates, row hashes) during a parallel run, then switching consumers.

Mention the volume (tables, TB), how history and incremental loads were handled, and your own part in it.

**Follow-ups:**
- How did you handle tables that kept changing during the migration?
- Which Teradata features were hardest to translate?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Round 2

**Asked:** 

---

### Q3: How did you trigger BigQuery jobs through Airflow?

**Answer:**
With the Google provider's **`BigQueryInsertJobOperator`**, passing the job configuration (query, destination, write disposition) and templated dates:

```python
from airflow.providers.google.cloud.operators.bigquery import BigQueryInsertJobOperator

load_curated = BigQueryInsertJobOperator(
    task_id="load_curated_sales",
    configuration={
        "query": {
            "query": "CALL `my-project.etl.load_sales`('{{ ds }}')",   # or inline SQL / a templated .sql file
            "useLegacySql": False,
        },
        "labels": {"pipeline": "sales", "run_date": "{{ ds_nodash }}"},
    },
    location="US",
    deferrable=True,          # frees the worker slot while BigQuery runs
)
```

Practical points: keep SQL in `.sql` files (templated with `{{ ds }}`); make each job idempotent (`MERGE`, or `WRITE_TRUNCATE` into the day's partition); add job labels for cost tracking; use a dedicated service account; and set retries and timeouts. For loads from Cloud Storage use `GCSToBigQueryOperator`, and for checks `BigQueryCheckOperator` / `BigQueryValueCheckOperator`.

**Follow-ups:**
- How do you make a BigQuery job idempotent when it's retried?
- Why use `deferrable=True` for long BigQuery jobs?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Round 2

**Asked:** 

---

### Q4: How did you implement data validation during migration?

**Also asked at:** TEKsystems

**Answer:**
Validate at increasing depth, and automate it so it runs every day of the parallel run:
1. **Row counts** per table and per partition (date).
2. **Aggregates:** sums, min/max and distinct counts of key numeric and date columns per partition.
3. **Hash comparisons:** row-level or column-level hashes on keys, either on all rows or on samples for huge tables.
4. **Schema checks:** column names, types and nullability.
5. **Report-level reconciliation** with business users.

Google's open-source **Data Validation Tool (DVT)** automates count, aggregate and row-hash comparisons between Teradata and BigQuery. When counts don't match, drill down by partition, then by key with an anti-join, to find missing or extra rows, and record each difference with its root cause (load issue, duplicates from SET tables, time-zone shift…).

**Follow-ups:**
- How would you compare hashes when string padding and time zones differ between systems?
- What tolerance, if any, would you accept for floating-point totals?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Round 2

**Asked:** 

---

### Q5: How did you migrate AutoSys jobs to Airflow?

**Answer:**
Treat it as a dependency-graph migration, not a one-to-one rewrite:
1. **Inventory:** export AutoSys JIL definitions (jobs, boxes, conditions, calendars, schedules, alarms) and group them by application.
2. **Map concepts:**
   | AutoSys | Airflow |
   |---|---|
   | Box job | A DAG, or a TaskGroup |
   | Command job | `BashOperator`, `SSHOperator`, or a native operator (BigQuery, Dataproc) |
   | File watcher | Sensor (`GCSObjectExistenceSensor`, deferrable) |
   | `condition: success(job_a)` | Task dependency, trigger rules |
   | Cross-box conditions | Datasets, `ExternalTaskSensor`, `TriggerDagRunOperator` |
   | Calendars / run windows | Cron schedules, timetables |
   | Alarms | Failure callbacks, alerts |
3. **Generate DAGs** from the parsed definitions where possible (a DAG factory), then review by hand.
4. **Replace legacy commands** with native GCP operators where the job ran SQL or scripts against the new platform.
5. **Parallel run:** compare run order, timings and outputs; cut over application by application with rollback.

**Biggest challenges** (usually asked as the follow-up): complex cross-box dependencies and custom calendars (holidays, business days), jobs relying on server-local scripts or environment variables, and agreeing on new alerting and on-call behaviour.

**Follow-ups:**
- How would you represent an AutoSys business-day calendar in Airflow?
- How did you validate that the migrated DAGs ran in the same order as before?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Round 2

**Asked:** 

---

### Q6: How do you handle a situation where data is inserted into BigQuery but the Airflow task fails?

**Answer:**
This is the classic **partial-success** case: the BigQuery job finished, but the Airflow task was marked failed (worker restart, timeout while polling, network error), so a retry might load the data **twice**.

Prevent it by design:
- **Idempotent writes:** `MERGE` on business keys, or `WRITE_TRUNCATE` / `INSERT OVERWRITE` of that run's partition, never blind `INSERT` appends.
- **Deterministic job IDs:** give the BigQuery job an ID built from the DAG, task and run date (e.g. `load_sales_20240601`); on retry, the operator finds the existing job instead of starting a new one (`BigQueryInsertJobOperator` reattaches to it).
- **Load-audit table:** record the run date and row count after a successful load, and check it before loading again.

If it already happened: check the BigQuery job history for that run, remove the duplicate rows (or restore the partition with time travel), then rerun idempotently.

**Follow-ups:**
- Why does a fixed job ID prevent a second load?
- How would you remove duplicates that a double load already created?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Round 2

**Asked:** 

---

### Q7: Explain partitioning and clustering with a practical example.

**Answer:**
Example: a sales table where analysts filter by date and by store or customer.

```sql
CREATE TABLE `my-project.sales.transactions`
(
  txn_id STRING,
  txn_date DATE,
  store_id STRING,
  customer_id STRING,
  amount NUMERIC
)
PARTITION BY txn_date                 -- typical queries: a day, a week or a month
CLUSTER BY store_id, customer_id      -- frequent filters and join keys, in order of use
OPTIONS (require_partition_filter = TRUE, partition_expiration_days = 1095);

-- Scans only October's partitions, then only the blocks for one store
SELECT SUM(amount)
FROM `my-project.sales.transactions`
WHERE txn_date BETWEEN '2024-10-01' AND '2024-10-31'
  AND store_id = 'S042';
```

- **Partitioning** splits the table by `txn_date`, so a one-month query reads about 1/36 of three years of data, and costs drop accordingly.
- **Clustering** sorts data within each partition by `store_id`, then `customer_id`, so the store filter skips most blocks.
- `require_partition_filter` stops accidental full scans; expiration drops old partitions automatically.

Check the effect with the bytes-processed estimate before and after.

**Follow-ups:**
- Why put `store_id` before `customer_id` in the clustering order?
- When would you not partition a table at all?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Round 2

**Asked:** 

---

### Q8: What is the difference between partitioning and clustering?

**Also asked at:** TEKsystems

**Answer:**
- **Partitioning** splits a table into segments based on a column (usually a date/timestamp, or an integer range) — BigQuery can skip entire partitions that don't match a query's filter, drastically cutting bytes scanned.
- **Clustering** sorts data *within* each partition (or the whole table if unpartitioned) by up to 4 columns — BigQuery uses this to further prune blocks it needs to read for filters/joins on those columns.
```sql
CREATE TABLE sales.orders (order_id STRING, region STRING, amount NUMERIC, order_date DATE)
PARTITION BY order_date
CLUSTER BY region, order_id;
```
Use partitioning for your primary time-based filter, and clustering for the next most common filter/join columns.

**Follow-ups:**
- How many partitions can a table have?
- When is clustering better than partitioning?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Round 2

**Asked:** 

## HCLTech

### Q9: What is the correct syntax for querying wildcard tables in BigQuery?

**Answer:**
Put the **whole table reference, including the asterisk, in backticks**, and filter tables with `_TABLE_SUFFIX`:

```sql
SELECT COUNT(*) AS events
FROM `my-project.analytics.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20240101' AND '20240131';
```

Rules: the wildcard can only appear at the end of the table name; the prefix should be as specific as possible (it matches every table starting with it, including unexpected ones); and the matched tables must have compatible schemas. Wildcard tables are mostly for date-sharded tables; prefer partitioned tables for new designs.

**Follow-ups:**
- Why does a short prefix like `events*` sometimes return wrong results?
- How do you migrate date-sharded tables to a partitioned table?

**Difficulty:** Easy


**Role:** 

**Round:** GCP Advanced Assessment

**Asked:** 

---

### Q10: How do you correct a wildcard table query for NOAA GSOD data?

**Answer:**
The usual mistakes are a missing backtick around the wildcard name or filtering the year in the wrong place. Corrected version:

```sql
SELECT stn, MAX(max) AS max_temp
FROM `bigquery-public-data.noaa_gsod.gsod*`
WHERE _TABLE_SUFFIX = '1940'
  AND max != 9999.9          -- 9999.9 marks missing values in this dataset
GROUP BY stn
ORDER BY max_temp DESC
LIMIT 10;
```

- The fully qualified name, including `*`, is inside **one pair of backticks**.
- The year is selected with `_TABLE_SUFFIX` (the part matched by `*`), so only that year's table is scanned.
- For a range of years: `WHERE _TABLE_SUFFIX BETWEEN '1940' AND '1944'`.

**Follow-ups:**
- What happens to cost if you filter on a data column instead of `_TABLE_SUFFIX`?
- How would you return the year as a column in the result?

**Difficulty:** Easy


**Role:** 

**Round:** GCP Advanced Assessment

**Asked:** 

---

### Q11: How would you migrate a CSV column from STRING to TIMESTAMP in BigQuery with minimal migration effort?

**Answer:**
Add a new `TIMESTAMP` column, populate it once from the existing `STRING` column, and point queries at the new column. Existing queries keep working, and future queries don't pay a cast on every run:

```sql
ALTER TABLE dataset.click_stream ADD COLUMN ts TIMESTAMP;

UPDATE dataset.click_stream
SET ts = SAFE_CAST(dt AS TIMESTAMP)
WHERE TRUE;
```

Then validate (`COUNTIF(ts IS NULL AND dt IS NOT NULL)` finds values that didn't parse), update the load process to fill `ts` for new rows, and migrate downstream queries gradually.

Alternatives and trade-offs:
- **A view that casts `dt`:** no migration, but every query pays for the cast and filters on it won't prune efficiently.
- **Recreating the table** (`CREATE TABLE ... AS SELECT ..., CAST(dt AS TIMESTAMP)`): clean result, but more migration effort and downstream changes at once.

**Follow-ups:**
- Why use `SAFE_CAST` instead of `CAST` here?
- How would you make the new column the partitioning column?

**Difficulty:** Medium


**Role:** 

**Round:** GCP Advanced Assessment

**Asked:** 

## TEKsystems

### Q12: Why did you choose Dataflow instead of performing transformations directly in BigQuery?

**Answer:**
Dataflow made sense because the transformations were **streaming and stateful**, not just set-based SQL:
- Records arrived continuously (CDC / Pub/Sub), and needed per-event parsing, validation, enrichment and deduplication before landing.
- Beam gives **windowing, watermarks and late-data handling**, which plain BigQuery SQL on a schedule doesn't.
- Bad records could be routed to a **dead-letter output** instead of failing a whole load job.
- It kept heavy parsing (nested JSON, type casting) off BigQuery slots, and wrote clean, partitioned data in one pass.

When BigQuery alone is the better choice: batch data already landed in BigQuery and the logic is set-based joins and aggregations. Then ELT with scheduled queries, dbt or Dataform is simpler and cheaper, so you choose based on latency, statefulness and how complex the transformation is.

**Follow-ups:**
- When would you move that logic back into BigQuery (ELT)?
- How do you compare the cost of Dataflow workers with BigQuery slots for the same job?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q13: If a Dataflow pipeline becomes slow, what would you check first?

**Answer:**
Work from the outside in:
1. **Job graph and step metrics:** find the step with the highest wall time and look at **system lag** and **data freshness** (streaming) to locate the bottleneck stage.
2. **Autoscaling:** is the job pinned at `max_num_workers`, or not scaling because of quota (CPUs, IPs)?
3. **Hot keys and skew:** "hot key detected" warnings, or one `GroupByKey` stage much slower than the rest. Fix with combiners, `with_hot_key_fanout`, or salting.
4. **Sinks and sources:** BigQuery write throughput or quota errors, slow external API calls, Pub/Sub backlog growth.
5. **Worker health:** OOM, GC pressure, CPU saturation. Consider larger machine types or smaller side inputs.
6. **Recent changes:** a new version, a bigger input or a schema change.

**Follow-ups:**
- How do you tell whether the slowness is in the source, a transform or the sink?
- What does a steadily growing system lag tell you?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q14: If BigQuery writes become the bottleneck, how would you optimize them?

**Answer:**
- **Use the right write API:** the **Storage Write API** (default and recommended in recent Beam versions) has higher throughput and lower cost than legacy streaming inserts; for batch, use **file loads**, which are free and handle large volumes.
- **Batch and parallelize:** larger batches per request, more parallel streams; for file loads, fewer and larger files.
- **Avoid per-row DML:** write to a staging table and run one `MERGE` per batch or partition.
- **Partitioning and clustering on the target:** write into partitioned tables and avoid touching many partitions per load.
- **Quotas:** check write and quota errors in logs; request increases or use separate projects for very high throughput.
- **Reduce data:** drop unused columns and pre-aggregate before writing.

**Follow-ups:**
- When is exactly-once Storage Write API mode worth its overhead?
- Why is row-by-row `UPDATE` in BigQuery an anti-pattern?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q15: How do you handle schema changes during CDC using Cloud Composer?

**Answer:**
Make the orchestration **schema-aware** instead of letting loads fail:
1. **Detect:** compare the incoming schema (from CDC metadata, Avro schema or the first file) with the target table in a Composer task, e.g. a `PythonOperator` using the BigQuery client or `INFORMATION_SCHEMA.COLUMNS`.
2. **Additive changes** (new nullable column): apply automatically with `ALTER TABLE ADD COLUMN`, or load with `schemaUpdateOptions=['ALLOW_FIELD_ADDITION']`.
3. **Breaking changes** (type change, rename, drop): branch (`BranchPythonOperator`) to a quarantine path and alert, then handle through a versioned migration (new column or table, backfill, swap views).
4. **Keep raw data:** land raw CDC events unchanged, so data can be replayed once the schema is fixed.
5. **Contracts:** keep expected schemas in version control and validate them in CI as well.

**Follow-ups:**
- What changes would you auto-apply, and which would you stop and alert on?
- How do views help downstream consumers during a schema change?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q16: How would you approach migrating a large Teradata data warehouse to BigQuery?

**Answer:**
1. **Assess:** inventory tables, views, macros, stored procedures, BTEQ scripts, ETL jobs and consumers; use query logs to find what's actually used.
2. **Plan:** choose an approach (lift-and-shift the schema first, then optimize), decide the order (by subject area), and set up the target landing zone (projects, IAM, datasets).
3. **Migrate the schema:** translate DDL, map data types, and design partitioning and clustering.
4. **Migrate the data:** historical backfill, then incremental loads.
5. **Translate code:** SQL, procedures and ETL pipelines.
6. **Validate:** row counts, aggregates and hashes; reconcile reports.
7. **Parallel run and cutover:** run both systems, switch consumers, keep a rollback plan.
8. **Optimize and decommission:** tune queries and cost, then retire Teradata.

**Follow-ups:**
- How would you decide which subject area to migrate first?
- What exit criteria would you use for the parallel run?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q17: How would you efficiently migrate a 3 TB fact table without timeouts?

**Answer:**
Split the work so no single operation is huge:
- **Extract in parallel chunks** by date range or key range, e.g. one file set per month with Teradata TPT, compressed **Avro or Parquet** files of about 100 MB–1 GB each.
- **Stage in Cloud Storage**, then use **batch load jobs** (`bq load` or the Data Transfer Service for Teradata). Load jobs are free, retry-safe and don't time out like long `INSERT ... SELECT` queries.
- **Load per partition** into a date-partitioned, clustered target, using partition decorators or one load per chunk, so a failure only reruns that chunk.
- **Track progress** in a control table (chunk, row count, status) for restartability.
- **Validate per chunk:** row counts and sums against the source before marking it done.

**Follow-ups:**
- How do you load into a specific partition with a load job?
- How would you handle rows that changed in Teradata during the migration?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q18: How would you optimize a BigQuery query that suddenly becomes slower after adding a JOIN?

**Answer:**
A new join usually means **more data scanned or a bad join shape**:
1. Look at the **execution graph** for the stage that got slow; compare bytes shuffled and records read before and after.
2. **Join explosion:** check that the join keys are unique on the side where they should be. A many-to-many join multiplies rows.
3. **Filter before joining:** apply partition filters and `WHERE` clauses to both sides first, and select only the needed columns.
4. **Join order and size:** put the largest table first so smaller tables can be broadcast; pre-aggregate the big side if possible.
5. **Skewed keys:** NULLs or one dominant key create a long-tail stage. Filter or handle those keys separately.
6. **Matching types:** joining `STRING` to `INT64` with `CAST` prevents optimizations.
7. **Clustering:** cluster both tables on the join key if the join is frequent.

**Follow-ups:**
- How can you spot a many-to-many join from the query plan?
- When would you denormalize instead of joining at query time?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q19: What would you check first in the BigQuery execution plan?

**Answer:**
In the query plan (the Execution details tab, or `INFORMATION_SCHEMA.JOBS` job stages):
- **Slowest stage:** compare `wait`, `read`, `compute` and `write` time. High *wait* means slot contention; high *compute* means expensive logic.
- **Records read vs written per stage:** a huge read with a tiny output means a missing filter or partition pruning didn't happen.
- **Shuffle and repartition stages:** large shuffles point at big joins or `GROUP BY`; check for spills.
- **Skew:** a stage where max time is far above average means skewed keys.
- **Bytes processed** for the job compared with what you expected from partition filters.

Then act: add partition filters, reduce columns, fix join keys, pre-aggregate, or add reservations if it's slot-bound.

**Follow-ups:**
- What does a large gap between average and maximum stage time indicate?
- How would you query job stage statistics for a scheduled query over time?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q20: How do you handle large or skewed BigQuery partitions?

**Answer:**
- **Skewed partitions** (one day or partition much bigger than others): consider a finer grain (hourly partitions), or partition on a different column, and **cluster** on the high-cardinality filter columns so BigQuery can prune blocks within the big partition.
- **Too many small partitions:** use monthly or yearly granularity (there's a 10,000-partition limit per table, and tiny partitions add overhead).
- **Very large partitions:** clustering is the main tool; also use partition filters and `require_partition_filter`.
- **Skewed join or aggregation keys inside a partition:** filter out NULL or default keys, or pre-aggregate, and salt if needed.
- **Check the distribution** with `INFORMATION_SCHEMA.PARTITIONS` (row counts and bytes per partition).

**Follow-ups:**
- How do you find the largest partitions of a table?
- When does integer-range partitioning make sense?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q21: What is the difference between BigQuery slots and slot reservations?

**Answer:**
- **Slots** are units of compute (CPU, memory, I/O) that BigQuery uses to execute query stages. With **on-demand** pricing you pay per TB scanned and share a large pool of slots.
- **Reservations** (capacity pricing, BigQuery editions) are slots you **buy or commit to** and assign to projects, folders or the organization. You pay for slot capacity instead of bytes scanned, with optional **autoscaling**.

| | On-demand | Reservations |
|---|---|---|
| Billing | Per TB processed | Per slot-hour (baseline + autoscale) |
| Capacity | Shared, best effort | Dedicated, predictable |
| Best for | Spiky or low usage | Steady heavy workloads, cost control |

Use separate reservations (e.g. ETL vs BI) with **assignments** so one workload can't starve the other.

**Follow-ups:**
- How do you decide between on-demand and capacity pricing?
- What is idle slot sharing between reservations?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q22: Explain a simple Airflow operator you have used in a DAG.

**Answer:**
For example, `GCSToBigQueryOperator` to load each day's files:

```python
from airflow.providers.google.cloud.transfers.gcs_to_bigquery import GCSToBigQueryOperator

load_orders = GCSToBigQueryOperator(
    task_id="load_orders",
    bucket="my-landing-bucket",
    source_objects=["orders/{{ ds }}/*.csv"],
    destination_project_dataset_table="my-project.staging.orders${{ ds_nodash }}",  # load into that day's partition
    source_format="CSV",
    skip_leading_rows=1,
    write_disposition="WRITE_TRUNCATE",   # rerun-safe: replaces only this partition
    autodetect=False,
    schema_object="schemas/orders.json",
)
```

Explain why you chose it: a templated date makes reruns and backfills idempotent, and `WRITE_TRUNCATE` on a partition avoids duplicates.

**Follow-ups:**
- Why load into a partition decorator instead of appending?
- How would you add a check that the load produced rows?

**Difficulty:** Easy


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q23: How do you execute a shell script on a Dataproc cluster from Cloud Composer?

**Answer:**
Prefer submitting it as a **Dataproc job**, not over SSH:
- Wrap the logic as a **Pig or Hive `sh` command** or, more commonly, a **PySpark or Spark job** that calls the script, and submit it with `DataprocSubmitJobOperator`.
- Or put the script in Cloud Storage and run it as an **initialization action** (for cluster setup) or through a small PySpark job that uses `subprocess` to run it.

```python
from airflow.providers.google.cloud.operators.dataproc import DataprocSubmitJobOperator

run_script = DataprocSubmitJobOperator(
    task_id="run_script",
    project_id="my-project", region="us-central1",
    job={
        "placement": {"cluster_name": "etl-cluster"},
        "pig_job": {"query_list": {"queries": ["sh gsutil cp gs://my-bucket/scripts/prepare.sh /tmp/ && sh /tmp/prepare.sh"]}},
    },
)
```

If the script must run on the master node interactively (rare), `SSHOperator` works, but it needs SSH keys and network access, and the job isn't tracked by Dataproc.

**Follow-ups:**
- What's the downside of running scripts over SSH from Composer?
- How would you create an ephemeral cluster around this job?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q24: When would you use SSHOperator versus DataprocSubmitJobOperator?

**Answer:**
| | `DataprocSubmitJobOperator` | `SSHOperator` |
|---|---|---|
| How | Dataproc Jobs API | Opens an SSH session to a VM |
| Tracking | Job ID, logs and status in Dataproc and Airflow | Only the command's exit code and stdout |
| Security | IAM through the service account | SSH keys, firewall rules, OS Login |
| Retries and idempotency | Clean resubmission | Partial state on the VM possible |
| Use for | Spark, PySpark, Hive and Pig jobs on Dataproc | One-off commands on a VM that isn't a Dataproc job |

Default to `DataprocSubmitJobOperator` (with ephemeral clusters through `DataprocCreateClusterOperator` / `DataprocDeleteClusterOperator`). Use `SSHOperator` only for legacy scripts that can't be packaged as a job.

**Follow-ups:**
- How would you migrate a cron job that SSHes into a VM onto Composer?
- How do you pass parameters to a PySpark job from Airflow?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q25: How do you configure retries, timeouts, and error handling in Airflow?

**Also asked at:** Deloitte

**Answer:**
Set defaults once in `default_args` and override them per task:

```python
from datetime import timedelta

default_args = {
    "retries": 3,
    "retry_delay": timedelta(minutes=5),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=30),
    "execution_timeout": timedelta(hours=1),     # kill a hung task
    "on_failure_callback": notify_failure,         # e.g. Slack, email or PagerDuty
}
```

- **Timeouts:** `execution_timeout` per task, `dagrun_timeout` per DAG run, and `timeout` on sensors (with `mode="reschedule"` or deferrable sensors).
- **Error handling:** make tasks **idempotent** so retries are safe; raise `AirflowSkipException` / `AirflowFailException` deliberately; use trigger rules (`all_done`) for cleanup tasks.
- **Alerting:** `on_failure_callback` and SLAs (`sla_miss_callback`), plus Cloud Monitoring alerts on DAG failures in Composer.

**Follow-ups:**
- Which failures should not be retried?
- What's the difference between `execution_timeout` and `dagrun_timeout`?

**Difficulty:** Easy


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q26: How would you design a low-latency CDC pipeline with an SLA of under two minutes?

**Answer:**
- **Capture:** **Datastream** (or Debezium on Kafka) reads the source database logs with seconds of latency.
- **Transport:** Pub/Sub (or Datastream writing to Cloud Storage with notifications).
- **Process:** a **streaming Dataflow** job parses change events, deduplicates them, orders them per key, and writes using the **Storage Write API**.
- **Serve:** write changes into a **staging or change table** in BigQuery and apply them with a frequent micro-batch `MERGE`, or use **BigQuery CDC upserts** (`_CHANGE_TYPE` with primary keys) for near-real-time tables.
- **Meeting the SLA:** keep each stage's latency measured (end-to-end lag metric), autoscale Dataflow, avoid large per-row DML, and alert when lag exceeds about 90 seconds.
- **Reliability:** a dead-letter path, replay from Pub/Sub or Cloud Storage, and idempotent writes.

**Follow-ups:**
- How would you measure end-to-end latency per record?
- Why might a per-event `MERGE` break a 2-minute SLA?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q27: Explain the architecture using Datastream, Pub/Sub, Dataflow, and BigQuery.

**Answer:**
```mermaid
flowchart LR
    DB[(Source DB<br/>MySQL / PostgreSQL / Oracle)] -->|log-based CDC| DS[Datastream]
    DS -->|change events| PS[Pub/Sub or GCS]
    PS --> DF[Dataflow streaming<br/>parse · dedupe · order · enrich]
    DF -->|Storage Write API| ST[(BigQuery change / staging table)]
    ST -->|MERGE or CDC upsert| TG[(BigQuery target tables)]
    DF -->|bad records| DLQ[(Dead-letter table / topic)]
```

- **Datastream** reads the transaction log (binlog, WAL, redo) without load on the source tables and emits inserts, updates and deletes with metadata (source timestamp, log position).
- **Pub/Sub** decouples capture from processing and allows replay.
- **Dataflow** handles parsing, schema mapping, deduplication by `(primary key, log position)`, late data and dead-lettering.
- **BigQuery** keeps a raw change history plus current-state tables built with `MERGE` (or native CDC upserts).

**Follow-ups:**
- Why keep a raw change table as well as the current-state table?
- When could Datastream write directly to BigQuery without Dataflow?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q28: How do you handle duplicate events and maintain ordering in CDC?

**Answer:**
- **Duplicates:** CDC and Pub/Sub are at-least-once, so give each change a **unique, ordered identifier** (source log position / LSN / SCN plus the primary key). Deduplicate in Dataflow (stateful dedupe or `Deduplicate` transform within a window), and make the BigQuery `MERGE` keep only the latest change per key using `ROW_NUMBER()` over the log position.
- **Ordering:** only order **per key**. Use Pub/Sub **ordering keys** on the primary key or partition by key in Kafka, and when applying, compare the incoming log position with the stored one (`WHEN MATCHED AND src.lsn > tgt.lsn THEN UPDATE`), so late or out-of-order events can't overwrite newer data.
- **Deletes:** apply them as soft deletes (`is_deleted`) or real deletes using the same ordering rule.

**Follow-ups:**
- Why is global ordering unnecessary and expensive?
- What happens if an older update arrives after a newer one?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q29: How do you handle schema evolution in a streaming CDC pipeline?

**Answer:**
- Use a format that **carries its schema** (Avro or Datastream's schema metadata) and a **schema registry** or contract.
- **Additive changes:** let the pipeline map unknown new fields to nullable columns, and evolve the BigQuery table automatically (`ALLOW_FIELD_ADDITION`, or add columns from Dataflow before writing).
- **Keep raw payloads:** write the raw event (JSON) alongside parsed columns, so nothing is lost while the parsed schema catches up.
- **Version the pipeline:** update the streaming Dataflow job with `--update`, or drain and relaunch with the new mapping.
- **Alert** on schema drift instead of silently dropping fields.

**Follow-ups:**
- How does writing the raw JSON payload help with schema evolution?
- What's the risk of auto-adding every new field?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q30: How do you handle breaking schema changes without losing data?

**Answer:**
Never let a breaking change drop data silently:
1. **Detect and divert:** validate each event against the expected schema; route non-conforming events to a **dead-letter or quarantine** table with the raw payload.
2. **Keep the raw stream:** retain Pub/Sub messages (topic retention) or raw files in Cloud Storage, so events can be replayed.
3. **Migrate deliberately:** for a type change or rename, add a **new column or table version**, deploy a pipeline version that writes both, backfill from raw data, then switch consumers through views.
4. **Replay** the quarantined events after the fix, idempotently.
5. Agree a **schema-change process** with the source team (notice period, contract tests).

**Follow-ups:**
- How would you handle a column changing from INT to STRING?
- How do views help you switch consumers without downtime?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q31: How do you implement dead-letter queues, checkpointing, and replay mechanisms?

**Answer:**
- **Dead-letter queue:** in Dataflow, use tagged outputs to send failed records (with error message and raw payload) to a dead-letter BigQuery table or Pub/Sub topic; on Pub/Sub, set a **dead-letter topic** with max delivery attempts.
- **Checkpointing:** Dataflow (Streaming Engine) checkpoints state and source positions automatically. For custom consumers, store offsets or watermarks after a successful write, never before.
- **Replay:** keep raw input (Pub/Sub topic retention or snapshots, raw files in Cloud Storage); **seek** a subscription to a timestamp or snapshot, or rerun a batch job over a time range. Sinks must be **idempotent** (`MERGE` on key plus log position) so replays don't duplicate data.
- **Monitoring:** alert on dead-letter volume and on backlog age.

**Follow-ups:**
- What would you store with each dead-lettered record?
- How do you replay one hour of data without duplicating rows already loaded?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q32: Explain BigQuery architecture.

**Answer:**
BigQuery is a serverless, fully-managed data warehouse that separates **storage** (columnar, distributed, automatically managed) from **compute** (a massive multi-tenant fleet that executes queries via the Dremel engine, dynamically allocating "slots" to your query). You never provision servers or storage size — you just load data and query it, and BigQuery scales compute out across thousands of workers for a single query if needed. Traditional warehouses (on-prem or fixed-cluster cloud DBs) tightly couple storage and compute, so scaling either means resizing the whole cluster.

**Follow-ups:**
- What are Dremel, Colossus and Jupiter?
- Why does columnar storage reduce cost?

**Difficulty:** Easy


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q33: How do you optimize a BigQuery query?

**Answer:**
- Check the query's **execution details** (stage breakdown, bytes shuffled, slot time) in the console or `bq show -j`.
- Confirm partition pruning is actually happening — a filter using a function on the partition column (e.g. `DATE(TIMESTAMP_COLUMN) = ...` instead of filtering the raw partition column) can defeat pruning.
- Look for a broadcast/shuffle-heavy join where one side is unexpectedly huge, or a `SELECT *` pulling far more columns than needed (columnar storage means you pay for columns scanned, not rows).
- Check `INFORMATION_SCHEMA.JOBS_BY_PROJECT` for historical bytes-processed/slot-time trends on that query.

**Follow-ups:**
- What do you look for in the query execution graph?
- How do you identify a skewed join stage?

**Difficulty:** Hard


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q34: What is the difference between a view and a materialized view?

**Answer:**
| | View | Materialized view |
|---|---|---|
| Stores | Only the **SQL definition** | **Precomputed results**, kept up to date |
| When the query runs | Every time the view is queried | Results are reused; BigQuery refreshes incrementally in the background (and can combine cached results with fresh changes) |
| Performance and cost | Same as running the underlying query | Faster and cheaper for repeated aggregations |
| Freshness | Always current | Current (BigQuery merges in recent changes), with refresh settings (`max_staleness`, refresh interval) |
| SQL restrictions | Almost any query | Limited: mostly aggregations and certain joins over base tables, no non-deterministic functions |

```sql
CREATE MATERIALIZED VIEW `my-project.sales.mv_daily_revenue` AS
SELECT txn_date, store_id, SUM(amount) AS revenue, COUNT(*) AS txns
FROM `my-project.sales.transactions`
GROUP BY txn_date, store_id;
```

Use a view for reusable logic and access control; a materialized view for heavy aggregations that dashboards query again and again. BigQuery can also rewrite queries on the base table to use a matching materialized view automatically.

**Follow-ups:**
- What does `max_staleness` trade off?
- Why can't every query become a materialized view?

**Difficulty:** Easy


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q35: What is an Authorized View?

**Answer:**
An authorized view lets users query a view **without having any access to the underlying tables**. You put the view in a separate dataset, grant users access to that dataset only, and then authorize the view on the source dataset ("Sharing → Authorize views"). The view runs with access to the source data, but users only ever see the columns and rows the view exposes.

Typical uses: sharing a filtered or aggregated slice of a sensitive table with another team, or exposing only non-PII columns. Related options are **authorized datasets** (authorize every view in a dataset at once) and **authorized routines** (the same idea for UDFs and table functions).

**Follow-ups:**
- How does an authorized view compare with row-level access policies and column-level policy tags?
- What happens to users' access if someone changes the view's SQL?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q36: Why did you migrate from Teradata to BigQuery?

**Answer:**
- **No infrastructure to manage:** no appliance refreshes, capacity planning or node expansion.
- **Elastic scale:** compute and storage are separated; pay per query or per slot, and scale for peaks.
- **Cost:** avoid large license and hardware renewals; cheap long-term storage.
- **Ecosystem:** native integration with Cloud Storage, Dataflow, Composer, Looker, BigQuery ML and Vertex AI.
- **New capabilities:** semi-structured data, streaming ingestion, sharing with authorized views and Analytics Hub.

In an interview, tie it to business outcomes: faster reports, lower total cost, and enabling ML.

**Follow-ups:**
- What are the risks of a Teradata migration?
- How would you build the cost case?

**Difficulty:** Easy


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q37: Why did you use Dataproc instead of directly loading files into BigQuery?

**Answer:**
Explain it with the reason that applied in your project. Typical reasons to process files in Dataproc (Spark) before BigQuery:
- **Complex parsing and cleansing** BigQuery load jobs can't do: fixed-width or multi-record files, mainframe or EBCDIC formats, nested XML, files needing row-level validation and quarantine.
- **Reusing existing Spark code or libraries** from the legacy platform (lift and shift of PySpark jobs).
- **Heavy transformations before landing** (dedupe, joins with reference data), producing clean Parquet in one pass.
- **Converting** many small or odd files into well-sized Parquet partitions.

And the trade-off: if the files are clean CSV, JSON, Avro or Parquet and the logic is SQL, **loading directly into BigQuery and transforming there (ELT)** is simpler and cheaper, since load jobs are free. Use ephemeral clusters or Dataproc Serverless so the Spark step doesn't add idle cost.

**Follow-ups:**
- When would you remove the Dataproc step?
- How did you size and schedule the Dataproc cluster?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q38: How do you handle failures during migration?

**Answer:**
- **Chunk everything** (by table and by date range), so a failure only reruns one chunk; track status in a **control table** (chunk, row count, status, attempt).
- **Retry transient errors** automatically (network, quota, load-job errors) with backoff in Composer; stop and alert on data errors.
- **Idempotent loads:** truncate-and-reload the chunk's partition, or `MERGE`, so reruns don't duplicate rows.
- **Quarantine bad data:** rejected rows go to an error table with the reason, instead of failing the whole load.
- **Validate after each chunk** (counts and sums against the source); mark it done only when it matches.
- **Keep the source as the system of record** until cutover, with a rollback plan.

**Follow-ups:**
- How do you resume a migration halfway through without reloading everything?
- What would you do if counts don't match for one chunk?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q39: What is CDC?

**Answer:**
**Change Data Capture** is the technique of capturing **only the changes** (inserts, updates, deletes) made to a source system, and delivering them downstream in order, instead of re-extracting full tables.

- **Log-based CDC** (best): reads the database transaction log (MySQL binlog, PostgreSQL WAL, Oracle redo, SQL Server CDC). Low source impact, captures deletes and the order of changes. Tools: Datastream, Debezium, GoldenGate.
- **Query-based CDC:** polls with a watermark column (`updated_at > last_run`). Simple, but misses hard deletes and puts load on the source.
- **Trigger-based:** database triggers write changes to an audit table (adds write overhead).

Benefits: near-real-time data, much less data moved, and history of changes. Downstream, changes are applied with `MERGE` (or SCD2) using a sequence number to keep the order.

**Follow-ups:**
- Why is log-based CDC preferred over timestamp polling?
- How do you apply deletes captured by CDC in BigQuery?

**Difficulty:** Easy


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q40: What is the difference between Datastream and Dataflow?

**Answer:**
They do different jobs and are often used together:

| | Datastream | Dataflow |
|---|---|---|
| What it is | Serverless **CDC and replication** service | Managed **Apache Beam** processing engine |
| Does | Reads database change logs (MySQL, PostgreSQL, Oracle, SQL Server) and delivers changes to Cloud Storage or **directly to BigQuery** | Any batch or streaming transformation: parsing, enrichment, joins, windowing, dedupe |
| Code | No code: configure source, destination, objects | You write the pipeline (Java, Python) or use templates |
| Transformations | Minimal (replication as-is) | Arbitrary logic |

Typical patterns: **Datastream → BigQuery** directly, for simple replication; **Datastream → Cloud Storage or Pub/Sub → Dataflow → BigQuery**, when changes need transformation, validation or routing (Google provides a Datastream-to-BigQuery Dataflow template).

**Follow-ups:**
- When is Datastream directly to BigQuery enough?
- What would push you to add Dataflow in between?

**Difficulty:** Easy


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q41: What is Pub/Sub?

**Answer:**
Pub/Sub is Google Cloud's fully managed, asynchronous messaging service. Producers and consumers are **decoupled**: they don't need to know about each other or be online at the same time.

```mermaid
flowchart LR
    P1[Publisher] --> T[Topic]
    P2[Publisher] --> T
    T --> S1[Subscription A] --> C1[Subscriber: Dataflow]
    T --> S2[Subscription B] --> C2[Subscriber: Cloud Run]
```

- **Publisher:** sends messages to a topic.
- **Topic:** a named channel that receives messages.
- **Subscription:** a named stream of messages from one topic to a consumer. **Each subscription gets its own copy** of every message.
- **Subscriber:** reads messages from a subscription and acknowledges them.

**Follow-ups:**
- How do you fan out the same events to two independent consumers?
- How does Pub/Sub compare with Kafka?

**Difficulty:** Easy


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q42: What is Cloud Composer?

**Answer:**
**Cloud Composer** (now Managed Service for Apache Airflow) is Google Cloud's **fully managed Apache Airflow** service for orchestrating workflows.
- You write DAGs in Python and upload them to the environment's Cloud Storage bucket; Composer runs the Airflow scheduler, workers, web server and database for you on GKE.
- It handles upgrades, scaling (Composer 2/3 autoscale workers), IAM integration, logging and monitoring.
- It has native operators for GCP services: BigQuery, Dataflow, Dataproc, Cloud Storage, Pub/Sub, Cloud Run, plus hundreds of other providers.

Use it for multi-step pipelines with dependencies, retries, backfills and SLAs across services. For a single scheduled call, Cloud Scheduler or Workflows is cheaper, because a Composer environment is always running.

**Follow-ups:**
- What does Composer manage for you compared with self-hosted Airflow?
- How do you install extra Python packages in Composer?

**Difficulty:** Easy


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q43: What is a DAG?

**Answer:**
A **Directed Acyclic Graph** — the definition of a workflow as a set of tasks and the dependencies between them (edges point one direction, no cycles allowed). Written as Python code; Airflow's scheduler parses these files to figure out what to run and when.
```python
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime

with DAG("daily_etl", start_date=datetime(2024,1,1), schedule_interval="@daily", catchup=False) as dag:
    extract = PythonOperator(task_id="extract", python_callable=extract_fn)
    transform = PythonOperator(task_id="transform", python_callable=transform_fn)
    load = PythonOperator(task_id="load", python_callable=load_fn)

    extract >> transform >> load
```

**Follow-ups:**
- Why must a DAG be acyclic?
- What's the difference between a DAG and a DAG run?

**Difficulty:** Easy


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q44: What is XCom in Airflow?

**Answer:**
XCom ("cross-communication") lets tasks push and pull small pieces of data between each other via the metadata database.
```python
def extract(**context):
    context["ti"].xcom_push(key="row_count", value=1000)

def transform(**context):
    n = context["ti"].xcom_pull(task_ids="extract", key="row_count")
```
With the TaskFlow API (`@task`), return values are automatically XCom'd — no manual push/pull needed. **Limitation**: XComs are meant for small metadata (IDs, counts, file paths), not for passing large datasets between tasks — the actual data should move through external storage (GCS, BigQuery), with the task just passing a reference/pointer.

**Follow-ups:**
- Where are XComs stored, and why shouldn't you pass large data through them?
- How does the TaskFlow API use XComs implicitly?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q45: What is catchup in Airflow?

**Answer:**
- `schedule_interval` (or `schedule` in newer Airflow) defines how often the DAG should run (cron expression, preset like `@daily`, or `timedelta`).
- **`catchup=True`** (default) tells Airflow to automatically run all missed intervals between `start_date` and now when a DAG is first turned on or was paused — this can trigger a burst of runs. **`catchup=False`** only runs from the most recent scheduled interval onward.
- **Backfilling** is manually triggering runs for past intervals (`airflow dags backfill`), useful for reprocessing historical data after a bug fix, independent of the `catchup` setting.

**Follow-ups:**
- What happens if `catchup=True` on a DAG with a start date a year ago?
- How do you run a backfill from the CLI?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q46: What are trigger rules?

**Answer:**
Trigger rules control when a task runs based on the state of its upstream tasks — the default is `all_success`. Others include `all_failed`, `one_success`, `all_done` (runs regardless of upstream success/failure), and `none_failed`.
```python
notify_failure = PythonOperator(
    task_id="notify_failure",
    python_callable=send_alert,
    trigger_rule="one_failed",   # run only if at least one upstream task failed
)
```
Common use case: a cleanup or alerting task that must run whether upstream tasks succeeded or failed (`trigger_rule="all_done"`).

**Follow-ups:**
- When would you use `all_done` or `one_failed`?
- How do you build a cleanup task that always runs?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q47: What are GCS storage classes?

**Answer:**
- **Standard**: frequently accessed data, highest cost per GB, no retrieval fee, no minimum storage duration.
- **Nearline**: accessed roughly monthly or less, lower storage cost, small retrieval fee, 30-day minimum storage duration.
- **Coldline**: accessed roughly quarterly or less, even lower storage cost, higher retrieval fee, 90-day minimum.
- **Archive**: accessed roughly once a year or less, lowest storage cost, highest retrieval fee, 365-day minimum.
Choose based on **expected access frequency**, not just age — accessing "cold"-classed data frequently costs more overall due to retrieval fees, even though storage itself is cheaper. **Autoclass** can manage this automatically based on actual observed access patterns instead of you predicting it upfront.

**Follow-ups:**
- What are the minimum storage durations and retrieval fees?
- What's Autoclass?

**Difficulty:** Easy


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q48: Difference between Cloud Functions and App Engine?

**Answer:**
| | Cloud Functions (Cloud Run functions) | App Engine |
|---|---|---|
| Model | **Event-driven functions**: a single-purpose piece of code | A **full web application** platform (standard or flexible environment) |
| Triggers | HTTP, Pub/Sub, Cloud Storage, Eventarc events | HTTP requests to your app's routes |
| Scale | Per request/event, down to zero | Automatic scaling of app instances (standard can scale to zero) |
| Use for | Glue code: react to a file landing, a message, a webhook | Web apps and APIs with many endpoints, background tasks, versions and traffic splitting |

For data engineering, Cloud Functions are common for **event triggers** (e.g. a file arrives in Cloud Storage → start a load or a DAG). App Engine is rarely used in data pipelines today; new web workloads usually go to **Cloud Run**.

**Follow-ups:**
- Why is Cloud Run usually chosen today over App Engine?
- How would you trigger a Composer DAG from a Cloud Function?

**Difficulty:** Easy


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q49: What is the difference between Dataproc and Dataflow?

**Answer:**
- **Dataproc**: choose when you have existing Spark/Hadoop/Hive code and expertise, need the broader Hadoop ecosystem (HDFS, Hive metastore, Presto), or want fine-grained cluster control.
- **Dataflow**: choose for a unified batch+streaming programming model (Apache Beam) with fully serverless, no-cluster-management execution, especially for new pipelines with no existing Spark investment.
They can coexist — e.g., legacy Spark ETL on Dataproc feeding data that a new streaming pipeline on Dataflow later consumes.

**Follow-ups:**
- Which would you pick for an existing Spark codebase?
- Which would you pick for a streaming job with complex windowing?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q50: What is a VPC?

**Answer:**
A **VPC (Virtual Private Cloud)** is a private, software-defined network in Google Cloud. In GCP it's **global**, with regional **subnets**.
- Resources (Compute Engine VMs, GKE, Dataproc clusters, Composer workers, Cloud SQL private IP) get private IPs in its subnets.
- **Firewall rules** control traffic; **routes** and **Cloud NAT** control outbound access without public IPs.
- **Private Google Access** lets resources without public IPs reach Google APIs (BigQuery, Cloud Storage).
- **Shared VPC** lets a central host project share networks with service projects; **VPC peering** and VPN or Interconnect connect to other networks and on-premises.
- **VPC Service Controls** add a security perimeter around services such as BigQuery and Cloud Storage to prevent data exfiltration.

In data platforms, VPC design matters for private Dataproc and Composer, connectivity to on-prem databases (Datastream, migrations), and security perimeters.

**Follow-ups:**
- What's the difference between a default network and a custom VPC?
- What do VPC Service Controls protect against?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

---

### Q51: How would you design a pipeline to load CSV and JSON files from GCS into BigQuery?

**Answer:**
```mermaid
flowchart LR
    SRC[Source drops CSV / JSON] --> GCS[(GCS landing<br/>dt=YYYY-MM-DD/)]
    GCS -->|object finalize event or sensor| CMP[Composer DAG]
    CMP --> VAL[Validate: schema, counts, file checks]
    VAL -->|good| LOAD[BigQuery load jobs → staging]
    VAL -->|bad| Q[(Quarantine bucket)]
    LOAD --> MERGE[MERGE / transform → curated tables]
    MERGE --> ARC[(Archive processed files)]
```
1. **Landing:** files arrive in a landing bucket with a date-based prefix; a GCS sensor (deferrable) or an event (Eventarc → Cloud Function → trigger DAG) starts processing.
2. **Validate:** file type, size, header and schema checks; bad files go to quarantine with an alert.
3. **Load:** `GCSToBigQueryOperator` / load jobs with **explicit schemas**: CSV (`skip_leading_rows`, delimiter, `allow_quoted_newlines`) and **newline-delimited JSON** (`NEWLINE_DELIMITED_JSON`, nested fields as `RECORD`). Load into staging tables or the day's partition (`WRITE_TRUNCATE` for idempotency); use `max_bad_records` only if partial loads are acceptable.
4. **Transform:** SQL `MERGE` into partitioned, clustered curated tables; flatten JSON with `UNNEST` where needed.
5. **Finish:** move processed files to an archive prefix, record counts in an audit table, alert on failures, and use lifecycle rules for old files.

**Follow-ups:**
- How would you handle a JSON file whose schema changes over time?
- How do you avoid loading the same file twice?

**Difficulty:** Medium


**Role:** GCP Data Engineer

**Round:** Technical evaluation

**Asked:** 

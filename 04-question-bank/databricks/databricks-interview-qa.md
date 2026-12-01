# Databricks — Interview Question Bank

> Format: Question · Answer · Follow-ups · Difficulty

---

### Q1: How do you process JSON, CSV and Parquet files with Azure Databricks and PySpark?

**Answer:**
```python
schema = "order_id STRING, order_ts TIMESTAMP, amount DECIMAL(10,2), customer STRUCT<id: STRING, city: STRING>"

csv_df = (spark.read.option("header", True).option("mode", "PERMISSIVE")
               .option("badRecordsPath", "/Volumes/main/raw/_bad/csv")
               .schema("order_id STRING, order_ts TIMESTAMP, amount DECIMAL(10,2)")
               .csv("abfss://landing@mylake.dfs.core.windows.net/orders_csv/"))

json_df = (spark.read.option("multiLine", True).schema(schema)
                .json("abfss://landing@mylake.dfs.core.windows.net/orders_json/")
                .select("order_id", "order_ts", "amount", "customer.id", "customer.city"))

parquet_df = spark.read.parquet("abfss://landing@mylake.dfs.core.windows.net/orders_parquet/")  # schema stored in the files

csv_df.write.mode("append").saveAsTable("main.bronze.orders")
```

Differences that matter: **CSV** needs header, delimiter, quoting and explicit types; **JSON** is often nested (flatten structs, explode arrays; `multiLine` for pretty-printed files); **Parquet** is columnar, typed and fast, so prefer it (or Delta) after ingestion. For continuous arrival, use **Auto Loader** (`cloudFiles.format`) instead of plain reads.

**Follow-ups:**
- Why avoid `inferSchema` for production CSV reads?
- How do you capture malformed rows instead of failing the job?

**Difficulty:** Easy

---

### Q2: How do you handle data partitioning and small-file compaction in Azure Databricks?

**Answer:**
- **Partition carefully:** only on low-cardinality columns that queries filter on (usually a date), and only for large tables (about 1 TB or more, partitions of about 1 GB). Over-partitioning creates many small files and slows everything down.
- **Prefer liquid clustering** (`CLUSTER BY (customer_id, order_date)`) for new Delta tables: it adapts to query patterns without a rigid directory layout and replaces partitioning plus Z-order.
- **Compaction:** `OPTIMIZE` merges small files into about 1 GB files; enable **optimized writes** and **auto compaction** (`delta.autoOptimize.*`) or **predictive optimization**, so it happens automatically.
- **Control output files:** avoid writing thousands of tiny files from streaming micro-batches (bigger trigger intervals, `maxFilesPerTrigger`), and `repartition` sensibly before writes.
- **Clean up** with `VACUUM` after compaction.

**Follow-ups:**
- Why is partitioning by `customer_id` usually a bad idea?
- How does liquid clustering differ from Z-ordering?

**Difficulty:** Medium

---

### Q3: What is Azure Databricks, and what are its main building blocks?

**Answer:**
Azure Databricks is a first-party Azure service running the **Databricks Data Intelligence Platform**, built on **Apache Spark** (with PySpark, Spark SQL, Scala and R) and Delta Lake:
- **Workspace:** the environment holding notebooks, files, jobs, dashboards and Git folders.
- **Compute:** all-purpose clusters (interactive), job clusters, **serverless** compute, and **SQL warehouses** for BI.
- **Notebooks and Git folders** for collaborative development; **Databricks Asset Bundles** (now Declarative Automation Bundles) for deploying code and jobs.
- **Lakeflow** (Jobs/Workflows, Declarative Pipelines (now Lakeflow pipelines), Connect) for orchestration, pipelines and ingestion.
- **Unity Catalog** for governance; **Delta Lake** as the storage format; ML and AI tooling (MLflow, model serving).

It integrates with Entra ID, ADLS Gen2, Key Vault, ADF, Event Hubs and Power BI.

**Follow-ups:**
- What's the difference between a cluster and a SQL warehouse?
- Why use Git folders instead of editing notebooks directly in the workspace?

**Difficulty:** Easy

---

### Q4: What is the Delta Lake transaction log, and how does it provide ACID guarantees?

**Answer:**
The transaction log is the `_delta_log/` folder: an ordered series of **JSON commit files** (`000…0010.json`), each listing the actions of one transaction (add or remove data files, metadata or schema changes, protocol), plus periodic **Parquet checkpoints** that summarize the state for fast reads.

How it gives ACID:
- **Atomicity:** a commit is a single file write. Readers see either all the files of a transaction or none.
- **Consistency and isolation:** writers use **optimistic concurrency**. They read the latest version, write data files, then try to commit version N+1; if another writer committed first, Delta checks for conflicts and retries or fails.
- **Durability:** commits are stored in cloud storage.
- **Snapshot reads:** a reader replays the log up to a version, which also enables time travel.

Data files are never modified in place; updates write new files and mark old ones as removed (until `VACUUM`).

**Follow-ups:**
- What happens when two jobs try to commit at the same time?
- Why are checkpoint files needed?

**Difficulty:** Medium

---

### Q5: What is Databricks Lakeflow?

**Answer:**
Lakeflow is Databricks' unified **data engineering** product family:
- **Lakeflow Connect:** managed **ingestion connectors** for databases (e.g. SQL Server with CDC) and SaaS apps (Salesforce, Workday, ServiceNow…), landing data in Unity Catalog tables with little code.
- **Lakeflow Declarative Pipelines** (now Lakeflow pipelines; formerly Delta Live Tables): you declare tables and transformations (SQL or Python); the platform handles dependencies, incremental processing, **data quality expectations**, CDC (`AUTO CDC`) and infrastructure.
- **Lakeflow Jobs** (formerly Workflows): orchestration of notebooks, scripts, pipelines, SQL and dbt tasks with dependencies, triggers, retries and notifications.

Together they cover ingestion → transformation → orchestration inside the platform.

**Follow-ups:**
- What do expectations in Declarative Pipelines do?
- When would you still use ADF instead of Lakeflow Connect?

**Difficulty:** Medium

---

### Q6: What are Databricks Workflows (Lakeflow Jobs), and how do you use them?

**Answer:**
Lakeflow Jobs (formerly Databricks Workflows) is the built-in **orchestrator**:
- A **job** is a DAG of **tasks**: notebooks, Python scripts or wheels, SQL, dbt, Declarative Pipelines (now Lakeflow pipelines), JARs, or other jobs, with dependencies (`depends_on`, run-if conditions), branching (`If/else`), loops (`For each`), and **job parameters**.
- **Triggers:** schedules (cron), file arrival, table updates, continuous mode, or the API.
- **Compute:** job clusters per task or shared, or serverless.
- **Operations:** retries, timeouts, **repair runs** (rerun only failed tasks), notifications, run history, and system tables for monitoring.
- Defined as code with **Databricks Asset Bundles** (now Declarative Automation Bundles) for CI/CD.

Use it when the work is mostly inside Databricks; use ADF or Airflow when orchestrating many external systems.

**Follow-ups:**
- What is a repair run?
- How would you trigger a job when new files arrive?

**Difficulty:** Medium

---

### Q7: What is Databricks Photon, and when does it help?

**Answer:**
Photon is Databricks' **native vectorized query engine**, written in C++, that runs Spark SQL and DataFrame operations instead of the JVM-based engine, with no code changes:
- Processes data in **columnar batches** using SIMD CPU instructions.
- Big speedups for SQL-heavy workloads: scans, joins, aggregations, Delta `MERGE`, `UPDATE` and `DELETE`, and writes to Delta and Parquet.
- Operators it doesn't support fall back to the regular engine automatically.

It's enabled on SQL warehouses and serverless by default, and optional on clusters (a higher DBU rate, often lower total cost because jobs finish faster). It helps less with Python UDF-heavy or RDD-based code.

**Follow-ups:**
- Which workloads benefit least from Photon?
- How would you decide whether Photon is worth its higher DBU rate?

**Difficulty:** Easy

---

> **Questions Q8 onward: last checked November 2026** against the Databricks and Azure Databricks docs. Databricks renamed several products in 2025–2026. Current names are used here, with the older names in brackets, because interviewers use both. See Databricks' [renamed products list](https://docs.databricks.com/aws/en/resources/product-name-changes).

---

### Q8: A user has been granted `SELECT` on a Unity Catalog table but still gets `PERMISSION_DENIED`. What do you check?

**Answer:**
`SELECT` on the table isn't enough by itself. Unity Catalog checks the whole path and the compute:
1. **Parent privileges:** the user needs `USE CATALOG` on the catalog **and** `USE SCHEMA` on the schema. This is the most common cause.
2. **Who the grant went to:** grants go to account-level users, groups or service principals. Check that the user is really in the group (`SHOW GRANTS ON TABLE main.sales.orders`), and that the group is an account group, not an old workspace-local group.
3. **Workspace binding:** a catalog can be bound to specific workspaces. If it's bound and this workspace isn't on the list, access fails even with the right grants.
4. **Compute:** the cluster must be Unity Catalog-capable (**standard** or **dedicated** access mode, not a legacy no-isolation cluster), or a SQL warehouse or serverless.
5. **Views and functions:** to query a view, the user needs `SELECT` on the view only, but the view's **owner** must still have access to the underlying tables. If the owner lost access, everyone's query fails.
6. **Storage paths:** reading files by path (`abfss://…`) needs `READ FILES` on the external location or volume, not `SELECT` on a table.

```sql
GRANT USE CATALOG ON CATALOG main TO `analysts`;
GRANT USE SCHEMA  ON SCHEMA  main.sales TO `analysts`;
GRANT SELECT      ON TABLE   main.sales.orders TO `analysts`;
```

Privileges are **inherited downwards**: `SELECT` granted on a schema applies to every current and future table in it, which is usually better than granting table by table.

**Follow-ups:**
- What does the `BROWSE` privilege allow?
- Who can grant privileges on an object: the owner, a metastore admin, or someone with `MANAGE`?

**Difficulty:** Medium

---

### Q9: How do row filters and column masks work in Unity Catalog?

**Answer:**
Both are SQL functions that Unity Catalog applies **every time** the table is queried, on any compute that supports them, so you don't need separate secure views.

- **Row filter:** a function that returns `BOOLEAN`. Rows where it returns false are hidden. One row filter per table.
- **Column mask:** a function that takes the column value (and optionally other columns) and returns a value of the same type: the real value for allowed users, a masked one for everyone else.

```sql
-- Row filter: managers see everything, everyone else sees only their region
CREATE FUNCTION main.gov.region_filter(region STRING)
RETURN is_account_group_member('sales_managers') OR region = 'West';

ALTER TABLE main.sales.customers SET ROW FILTER main.gov.region_filter ON (region);

-- Column mask: only the pii_readers group sees full emails
CREATE FUNCTION main.gov.mask_email(email STRING)
RETURN CASE WHEN is_account_group_member('pii_readers') THEN email
            ELSE concat('***@', split_part(email, '@', 2)) END;

ALTER TABLE main.sales.customers ALTER COLUMN email SET MASK main.gov.mask_email;
```

Notes:
- To attach a filter or mask you must own the table (or have `MANAGE` and `SELECT` on it) and have `EXECUTE` on the function.
- Remove them with `ALTER TABLE … DROP ROW FILTER` / `ALTER COLUMN … DROP MASK` **before** dropping the function. Otherwise the table becomes unreadable.
- Keep the functions simple. They run for every query, and lookups against large mapping tables slow queries down.
- For many tables, use **ABAC policies** (next question) instead of setting a filter on each table by hand.

**Follow-ups:**
- How would you drive the row filter from a mapping table of user → allowed regions?
- What is the difference between this and a dynamic view?

**Difficulty:** Medium

---

### Q10: What is attribute-based access control (ABAC) in Unity Catalog, and when would you use it instead of table-level filters and masks?

**Answer:**
ABAC lets you write **one policy** that applies to every table matching a **governed tag**, instead of attaching filters and masks table by table.

- **Governed tags** are account-level tags with controlled values (for example `pii = email`), applied to catalogs, schemas, tables or columns. Data classification can suggest and apply them automatically.
- **Policies** (`CREATE POLICY`) are set on a catalog, schema or table and say: for these principals, apply this row filter or column mask to any table or column with this tag.

```sql
CREATE FUNCTION main.gov.last4(val STRING, n INT) RETURN right(val, n);

CREATE POLICY mask_tax_id ON SCHEMA main.hr
  COLUMN MASK main.gov.last4
  TO `account users` EXCEPT `hr_admins`
  FOR TABLES
  MATCH COLUMNS has_tag_value('pii', 'tax_id') AS tax_col
  ON COLUMN tax_col
  USING COLUMNS (4);
```

A new table in `main.hr` with a column tagged `pii = tax_id` is masked automatically, with no extra work from the table owner.

| | Table-level filter or mask | ABAC policy |
|---|---|---|
| Scope | One table | Every matching table under a catalog or schema |
| Driven by | Function attached to the table | Governed tags |
| Who controls it | Table owner can change or remove it | Set higher up; table owners can't override it |
| Best for | A few special cases | Consistent rules across many tables |

Status (checked November 2026): ABAC row filter and column mask policies, governed tags and data classification are **generally available**. Some parts, such as DENY policies, metastore-level policies and policies on views, are still **Beta**. Creating policies needs Databricks Runtime 16.4 or above, or serverless compute.

**Follow-ups:**
- Who should be allowed to apply governed tags, and why does that matter for security?
- What happens if both a table-level mask and an ABAC policy apply to the same column?

**Difficulty:** Hard

---

### Q11: What is the difference between managed and external tables (and volumes) in Unity Catalog?

**Answer:**
| | Managed table | External table |
|---|---|---|
| Data location | Storage that Unity Catalog manages (metastore, catalog or schema managed location) | A path you choose in an **external location** |
| `DROP TABLE` | Deletes the table; the data files are removed after 7 days (`UNDROP TABLE` can restore it until then) | Deletes only the metadata; the files stay |
| Formats | Delta or Iceberg | Delta, Parquet, CSV, JSON, Avro, ORC, text |
| Optimizations | **Predictive optimization**, automatic liquid clustering and other automatic maintenance | You run `OPTIMIZE` / `VACUUM` yourself |
| Access by path | Not supported; always through the table name | Possible with `READ FILES` on the external location |

Databricks recommends **managed tables by default**. External tables make sense when other tools must write to the same files directly, when data must stay in an existing path, or during a migration.

**Volumes** are the same idea for **non-tabular files** (CSV drops, images, PDFs, JARs): a *managed volume* lives in managed storage, an *external volume* points at an external location. You access files as `/Volumes/<catalog>/<schema>/<volume>/path`, governed by `READ VOLUME` / `WRITE VOLUME`. Volumes replace DBFS mounts.

**Follow-ups:**
- How would you set a different managed storage location for the `prod` catalog?
- Why are DBFS mounts discouraged with Unity Catalog?

**Difficulty:** Easy

---

### Q12: How would you migrate tables from the legacy Hive metastore to Unity Catalog?

**Answer:**
1. **Assess:** inventory databases, tables (managed vs external, Delta vs other formats), views, jobs, clusters and grants. The **UCX** toolkit (Databricks Labs) automates the assessment and much of the migration.
2. **Set up Unity Catalog:** metastore attached to the workspace, storage credentials (Azure: an access connector with a managed identity), external locations for existing data paths, and catalogs per environment.
3. **Move the tables:**
   - **External Hive tables** → register them in place with `SYNC` (no data copy):
     ```sql
     SYNC SCHEMA main.sales FROM hive_metastore.sales DRY RUN;   -- check first
     SYNC SCHEMA main.sales FROM hive_metastore.sales;
     ```
   - **Managed Hive tables in workspace (DBFS) storage** → copy them with `CREATE TABLE … DEEP CLONE` (or CTAS) into a Unity Catalog managed table.
   - **Non-Delta or Hive SerDe tables** → convert to Delta first, or rewrite with CTAS.
4. **Re-create permissions** as Unity Catalog grants to account groups (the old table ACLs don't carry over).
5. **Update code and compute:** three-level names (`main.sales.orders`), volumes instead of mounts, and jobs on standard or dedicated access mode.
6. **Run both in parallel**, compare row counts and checksums, then switch consumers and make the old tables read-only.

**Hive metastore federation** is an alternative for a gradual move: Unity Catalog governs the Hive tables without copying them, and workloads migrate one at a time.

**Follow-ups:**
- Why can't `SYNC` handle managed tables stored in DBFS?
- How do you keep jobs working while tables move?

**Difficulty:** Hard

---

### Q13: How does liquid clustering work, and when would you use `CLUSTER BY AUTO`?

**Answer:**
Liquid clustering groups rows with similar values of the **clustering keys** into the same files, so queries that filter on those keys skip most files. Compared with partitioning and Z-order (see Q2 for the basics):
- **Incremental:** `OPTIMIZE` clusters only new or unclustered data instead of rewriting whole partitions, and with recent runtimes some clustering happens on write.
- **Keys can change** with `ALTER TABLE … CLUSTER BY (…)` without rewriting existing data. New data follows the new keys.
- **Good with high-cardinality keys** such as `customer_id`, where partitioning would create millions of small files.
- Up to **4** clustering keys; they must be columns with collected statistics.

```sql
CREATE TABLE main.sales.orders (order_id BIGINT, customer_id BIGINT, order_ts TIMESTAMP, amount DECIMAL(10,2))
CLUSTER BY (customer_id, order_ts);

ALTER TABLE main.sales.orders CLUSTER BY AUTO;   -- let Databricks choose and change keys
OPTIMIZE main.sales.orders;                       -- cluster data written since the last run
```

**Automatic liquid clustering** (`CLUSTER BY AUTO`, generally available) looks at the table's query history and picks, and later changes, the keys when the expected savings outweigh the cost of reclustering. It needs a **Unity Catalog managed table** with **predictive optimization** on, and Databricks Runtime 15.4 LTS or above. Use it when query patterns change or nobody owns the tuning. Choose keys yourself when you know the main filters and need predictable behavior.

You can't combine liquid clustering with partitioning or `ZORDER` on the same table.

**Follow-ups:**
- How would you check which keys automatic clustering picked?
- When would partitioning still be the better choice?

**Difficulty:** Medium

---

### Q14: What is predictive optimization, and how do you check what it did?

**Answer:**
Predictive optimization is a Databricks-managed service that runs table maintenance on **Unity Catalog managed tables**, on serverless compute, when it decides the work is worth it:
- **`OPTIMIZE`** (compaction, and clustering for liquid-clustered tables)
- **`VACUUM`** (removes unreferenced files after the retention period)
- **`ANALYZE`** (keeps statistics up to date for data skipping and the query optimizer)
- Choosing keys for `CLUSTER BY AUTO` tables

It's **enabled by default** for new accounts, and Databricks is gradually turning it on for older ones. It can be enabled or disabled per account, catalog or schema:

```sql
ALTER CATALOG main ENABLE PREDICTIVE OPTIMIZATION;
ALTER SCHEMA main.scratch DISABLE PREDICTIVE OPTIMIZATION;

-- What ran, on which tables, and at what estimated cost
SELECT table_name, operation_type, operation_status, usage_quantity, start_time
FROM system.storage.predictive_optimization_operations_history
WHERE catalog_name = 'main'
ORDER BY start_time DESC;
```

What it **doesn't** do: it doesn't run on external tables, doesn't fix a bad data model, and doesn't replace sensible write patterns (for example, avoiding thousands of tiny streaming files). It runs on serverless, so it appears on the bill; check the history table for cost.

**Follow-ups:**
- Why does predictive optimization only work on managed tables?
- After enabling it, would you remove your scheduled `OPTIMIZE` and `VACUUM` jobs?

**Difficulty:** Medium

---

### Q15: What are deletion vectors in Delta Lake, and what are the trade-offs?

**Answer:**
Without deletion vectors, deleting or updating one row means **rewriting the whole Parquet file** that contains it. With deletion vectors, Delta writes a small file that marks the affected rows as deleted (a bitmap), and readers skip those rows. Updates write the new row version to a new file and mark the old one.

- **Pros:** much faster `DELETE`, `UPDATE` and `MERGE` that touch a few rows in many files (GDPR deletes, small CDC batches); they enable **row-level concurrency** (Q16).
- **Cons:** reads do a little extra work until the files are rewritten; external readers must support the newer Delta protocol.
- **Cleanup:** marked rows are physically removed when files are rewritten by `OPTIMIZE` (or `REORG TABLE … APPLY (PURGE)`), and the old files are removed by `VACUUM`.

```sql
ALTER TABLE main.sales.orders SET TBLPROPERTIES ('delta.enableDeletionVectors' = true);
DELETE FROM main.sales.orders WHERE customer_id = 1042;      -- writes a deletion vector, not new Parquet
REORG TABLE main.sales.orders APPLY (PURGE);                 -- rewrite files to drop deleted rows
```

A workspace setting controls whether **new tables** get deletion vectors automatically. Databricks is rolling out a default of "all new tables", but the current default varies by region.

**Follow-ups:**
- For a GDPR "right to be forgotten" request, when is the data really gone from storage?
- Which external readers could break after you enable deletion vectors?

**Difficulty:** Medium

---

### Q16: Two jobs write to the same Delta table and one fails with `ConcurrentAppendException`. How do you fix it?

**Answer:**
Delta uses **optimistic concurrency**: each writer commits a new version. If another commit changed data this transaction read, the later commit fails rather than produce wrong results. `ConcurrentAppendException` means another job added files in the part of the table this operation read (for example, during a `MERGE` or `DELETE`).

Fixes, roughly in order:
1. **Make the transactions disjoint:** give each job an explicit predicate on the data it touches, so Delta can see they don't overlap. For example, add `t.region = 'West'` or a date range to the `MERGE` condition, not just the key.
2. **Use row-level concurrency:** on tables with **deletion vectors** that are **liquid-clustered or unpartitioned**, Databricks detects conflicts per **row** instead of per file, so jobs changing different rows in the same file both succeed. Partitioned tables don't get this.
3. **Change the design:** let one job own writes to the table and have the others append to a staging table it merges from. Or run the jobs one after the other (job dependencies) instead of in parallel.
4. **Retry:** wrap the write in a retry with backoff for occasional conflicts. Delta writes are atomic, so a retry is safe if the logic is idempotent.

`OPTIMIZE` running at the same time as writers is a common trigger. On tables with deletion vectors and row-level concurrency it conflicts far less, except with `ZORDER BY`.

**Follow-ups:**
- What is the difference between the `WriteSerializable` and `Serializable` isolation levels?
- Why don't two plain appends to the same table conflict?

**Difficulty:** Hard

---

### Q17: What is the difference between a shallow clone and a deep clone of a Delta table?

**Answer:**
| | Shallow clone | Deep clone |
|---|---|---|
| What's copied | Only the table metadata; data files are **referenced** from the source | Metadata **and** all data files |
| Speed and cost | Seconds, almost no storage | Takes time and storage proportional to table size |
| Independence | Depends on the source's files; a `VACUUM` on the source can break it | Fully independent |
| Typical use | Short-lived test copies, trying a risky `MERGE` on prod-sized data | Backups, archiving, moving data to another catalog or region, migrations |

```sql
CREATE TABLE dev.sales.orders_test SHALLOW CLONE main.sales.orders;
CREATE OR REPLACE TABLE backup.sales.orders_20261201 DEEP CLONE main.sales.orders VERSION AS OF 120;
```

Changes to a clone never affect the source. Re-running a deep clone into the same target copies only the changes, which makes it handy for incremental backups.

**Follow-ups:**
- Why is a shallow clone risky as a long-term backup?
- How does a clone differ from `CREATE TABLE AS SELECT`?

**Difficulty:** Easy

---

### Q18: Which data quality rules can you enforce in a Delta table itself, and how do identity and generated columns work?

**Answer:**
- **`NOT NULL`** and **`CHECK` constraints** are enforced on every write. A write with a violating row **fails as a whole**.
- **Primary and foreign keys** in Unity Catalog are **informational only** (not enforced). They document the model, help BI tools, and with `RELY` let the optimizer simplify some queries.
- **Identity columns** generate unique, increasing surrogate keys (not guaranteed to be consecutive).
- **Generated columns** are computed from other columns on write, for example a date from a timestamp.

```sql
CREATE TABLE main.sales.orders (
  order_sk    BIGINT GENERATED ALWAYS AS IDENTITY,
  order_id    STRING NOT NULL,
  order_ts    TIMESTAMP NOT NULL,
  order_date  DATE GENERATED ALWAYS AS (CAST(order_ts AS DATE)),
  amount      DECIMAL(10,2),
  CONSTRAINT pk_orders PRIMARY KEY (order_id)
);
ALTER TABLE main.sales.orders ADD CONSTRAINT positive_amount CHECK (amount >= 0);
```

Caveats: identity columns can limit concurrent writes to the table, and constraints fail the whole batch. To keep good rows and set bad ones aside, use pipeline **expectations** (Q21) or a quarantine table.

**Follow-ups:**
- Why might you avoid identity columns in a table with many concurrent writers?
- What happens to existing rows when you add a `CHECK` constraint?

**Difficulty:** Medium

---

### Q19: What is the `VARIANT` type, and when would you use it instead of a JSON string or a `STRUCT`?

**Answer:**
`VARIANT` stores semi-structured data (JSON-like) in an efficient binary format. It's **generally available** on Databricks (Runtime 15.4 LTS and above), and frequently used fields can be **shredded** into hidden columns so queries on them are fast.

| | JSON as `STRING` | `STRUCT` | `VARIANT` |
|---|---|---|---|
| Schema | None; parse on every query | Fixed; changes need schema evolution | Flexible; any shape per row |
| Query speed | Slow (re-parses text) | Fast | Fast, close to `STRUCT` for common fields |
| Good for | Raw archive only | Stable, well-known schemas | Event payloads, API responses, schemas that change often |

```sql
CREATE TABLE main.raw.app_events (event_id STRING, payload VARIANT);

INSERT INTO main.raw.app_events
SELECT 'e-1', parse_json('{"device": {"os": "android"}, "items": [{"sku": "A1", "qty": 2}]}');

SELECT payload:device.os::STRING            AS os,
       payload:items[0].qty::INT            AS first_qty
FROM main.raw.app_events;
```

Limits: a `VARIANT` column can't be a partition or clustering key, or be used in `GROUP BY`, `ORDER BY` or `DISTINCT` directly (cast the extracted field first). Enabling it adds a table feature that some external Delta readers may not support. A common design is `VARIANT` in bronze, then typed columns in silver.

**Follow-ups:**
- How would you ingest JSON files straight into a `VARIANT` column with Auto Loader?
- When would you still flatten into typed columns?

**Difficulty:** Medium

---

### Q20: In Lakeflow pipelines (formerly Delta Live Tables), what's the difference between a streaming table, a materialized view and a view?

**Answer:**
| | Streaming table | Materialized view | View (temporary) |
|---|---|---|---|
| Processing | Each input row processed **once** (incremental, append-style) | Result kept correct for the current source data; refreshed incrementally when possible, otherwise recomputed | Not stored; computed when used |
| Typical source | Files (Auto Loader), Kafka/Event Hubs, CDC feeds | Silver and gold tables: joins, aggregates | Intermediate steps, checks |
| Handles updates or deletes in the source | No: it only sees new rows (use `AUTO CDC` for change feeds) | Yes | Yes |
| Medallion layer | Bronze, and silver for append-only data | Silver and gold | Anywhere |

```sql
CREATE OR REFRESH STREAMING TABLE bronze_orders
AS SELECT *, _metadata.file_path AS source_file
FROM STREAM read_files('/Volumes/main/raw/landing/orders/', format => 'json');

CREATE OR REFRESH MATERIALIZED VIEW gold_daily_revenue
AS SELECT CAST(order_ts AS DATE) AS order_date, SUM(amount) AS revenue
FROM silver_orders GROUP BY ALL;
```

In Python the module is now `from pyspark import pipelines as dp`, with `@dp.table` (streaming table) and `@dp.materialized_view`. The old `import dlt` still works but isn't recommended. Lakeflow pipelines build on the open-source **Apache Spark Declarative Pipelines** project. Some features, such as `AUTO CDC`, are Databricks-only.

**Follow-ups:**
- Why would a streaming table give wrong results for a `SUM` over a source that receives updates?
- What does a full refresh do to a streaming table, and when is it dangerous?

**Difficulty:** Medium

---

### Q21: How do expectations work in Lakeflow pipelines, and how would you quarantine bad rows?

**Answer:**
An **expectation** is a named data quality rule on a pipeline table. You choose what happens when a row breaks it:

| Action | SQL | Effect |
|---|---|---|
| Warn (default) | `EXPECT (cond)` | Row is kept; the violation is counted in the pipeline metrics |
| Drop | `EXPECT (cond) ON VIOLATION DROP ROW` | Row is removed; counted |
| Fail | `EXPECT (cond) ON VIOLATION FAIL UPDATE` | The update stops; nothing is written for that flow |

```sql
CREATE OR REFRESH STREAMING TABLE silver_orders (
  CONSTRAINT has_id        EXPECT (order_id IS NOT NULL)  ON VIOLATION DROP ROW,
  CONSTRAINT valid_amount  EXPECT (amount >= 0)          ON VIOLATION DROP ROW,
  CONSTRAINT known_status  EXPECT (status IN ('NEW', 'PAID', 'SHIPPED', 'CANCELLED'))
)
AS SELECT * FROM STREAM bronze_orders;
```

**Quarantine pattern:** dropped rows are lost, so for important data write the inverse rule into a separate table:

```sql
CREATE OR REFRESH STREAMING TABLE quarantine_orders
AS SELECT * FROM STREAM bronze_orders
WHERE order_id IS NULL OR amount < 0;
```

Metrics for each expectation (rows passed and failed) are in the **pipeline event log**, which you can query to build quality dashboards and alerts. Use **fail** only for rules where bad data must never get through (for example, a broken primary key in a finance table).

**Follow-ups:**
- How would you alert when more than 1% of rows fail an expectation?
- How do you keep the same rules in one place for many tables?

**Difficulty:** Medium

---

### Q22: What Structured Streaming triggers does Databricks support, and how do you choose one?

**Answer:**
| Trigger | Behavior | Use when |
|---|---|---|
| Default (none set) | Starts the next micro-batch as soon as the previous one finishes | Continuous, low-latency pipelines on always-on compute |
| `processingTime="5 minutes"` | One micro-batch per interval | Steady streams where minutes of latency are fine; fewer, bigger files |
| `availableNow=True` | Processes everything available now in several batches, then **stops** | Incremental batch jobs on a schedule: streaming semantics at batch cost |
| Real-time mode | Very low (sub-second) latency, processing records as they arrive | Fraud scoring, alerting, operational use cases |

```python
(spark.readStream.table("main.bronze.orders")
      .writeStream
      .option("checkpointLocation", "/Volumes/main/chk/silver_orders")
      .trigger(availableNow=True)
      .toTable("main.silver.orders"))
```

**Real-time mode** is generally available, but (as of November 2026) only on **classic compute** (Runtime 16.4 and above), not serverless, and with restrictions on supported sources, sinks and output modes. Check the docs before planning on it.

Rules that apply to every trigger:
- **One checkpoint per query**, never shared or reused for a different query. Deleting it means reprocessing from the start (or from a starting version you set).
- Changing the trigger type keeps the checkpoint, but some query changes (for example, changing stateful operations) need a new checkpoint.
- Serverless notebooks and jobs support only incremental batch (`availableNow`). The default and `processingTime` triggers aren't supported there. For always-on streaming, use classic compute or a pipeline in continuous mode.

**Follow-ups:**
- Why is `availableNow` usually cheaper than an always-on stream?
- What happens if two queries share a checkpoint location?

**Difficulty:** Medium

---

### Q23: What are the pros and cons of serverless compute for notebooks, jobs and pipelines?

**Answer:**
**Pros:**
- Starts in seconds, with no cluster configuration or Runtime upgrades to manage.
- Scales automatically, and you pay only while work runs (no idle clusters).
- Photon and the latest optimizations are always on; Databricks patches it.

**Cons and limits:**
- Runs on **Spark Connect**: no RDD APIs, no `sparkContext`, and only a small set of `spark.conf` settings.
- **Python and SQL only** (no R or Scala notebooks).
- No custom init scripts or JARs from arbitrary locations; libraries come from environment settings.
- Networking goes through serverless features (network connectivity configurations and serverless egress control) rather than your own VNet.
- Less direct control over cost per job. Attribute it with serverless usage policies and system tables (Q30).
- Choose a **performance-optimized** mode for fast startup, or **standard** mode for scheduled jobs and pipelines that can wait a few minutes at lower cost.

**Choose classic job compute** when you need RDDs, Scala or R, GPUs, custom images, specific Spark settings, real-time mode streaming, or a long, steady workload that's cheaper on reserved VMs.

**Follow-ups:**
- A notebook works on a classic cluster but fails on serverless with a `sparkContext` error. What do you change?
- How would you compare the cost of the same job on serverless and classic compute?

**Difficulty:** Medium

---

### Q24: What SQL warehouse types does Databricks offer, and how do you size and scale one?

**Answer:**
| Type | Notes |
|---|---|
| **Serverless** | Starts in seconds; Photon, Predictive I/O and **Intelligent Workload Management**. Recommended for BI, ad hoc SQL and SQL-based ETL |
| **Pro** | Photon and Predictive I/O, but compute runs in your cloud account and takes minutes to start. Use when serverless isn't available or custom networking is needed |
| **Classic** | Photon only; entry-level performance |

**Sizing:**
- **Size (2X-Small … 4X-Large)** controls the compute per cluster and so the speed of **one** heavy query. Make it bigger if single queries spill to disk or are too slow.
- **Scaling (min and max clusters)** adds clusters for **concurrency**. Increase the maximum if queries wait in the queue at busy times.
- **Auto stop** after a few idle minutes (serverless can stop quickly because it restarts fast).

Monitor the query history, the warehouse monitoring page, and `system.compute.warehouse_events` for queueing and spills. Separate warehouses for BI and for heavy ETL keep one from slowing the other.

Note: the UI creates serverless warehouses by default, but the API creates classic ones unless you ask for serverless.

**Follow-ups:**
- Dashboards are slow only at 9 AM. Do you increase the size or the maximum number of clusters?
- When would you use a SQL warehouse instead of a cluster for ETL?

**Difficulty:** Medium

---

### Q25: What are standard and dedicated access modes on Databricks compute?

**Answer:**
Access mode decides how a classic cluster isolates users and which Unity Catalog features work:
- **Standard** (formerly *shared*): many users share the cluster safely, with each user's code isolated. Recommended for most workloads. Like serverless, it uses Spark Connect-style isolation, so RDD APIs and some low-level features aren't available.
- **Dedicated** (formerly *single user*): assigned to **one user or one group**. Supports everything: RDD APIs, R, the ML runtime and GPUs. Use it for those workloads, or for jobs that run as one service principal.
- **Auto** (UI default): Databricks picks one for you based on the chosen runtime.
- **No isolation shared** and credential passthrough are **legacy** modes without Unity Catalog support. Don't use them for new work.

Fine-grained controls (row filters, column masks, views over tables the user can't see) are enforced on standard compute. On dedicated compute some of these queries are run through serverless behind the scenes for filtering.

**Follow-ups:**
- A data scientist needs R and GPUs. Which access mode do you give them?
- Why are legacy no-isolation clusters a governance risk?

**Difficulty:** Easy

---

### Q26: What is OpenSharing (formerly Delta Sharing), and how do the two sharing modes differ?

**Answer:**
OpenSharing is the open protocol (now a Linux Foundation project) and Databricks feature for **sharing live data without copying it**. The provider creates a **share** (a set of tables, views, volumes, notebooks or models) and grants it to a **recipient**. Recipients read the current data directly from the provider's storage.

| | Databricks-to-Databricks | Open sharing |
|---|---|---|
| Recipient | Another Unity Catalog-enabled Databricks workspace (any cloud or region) | Any client: pandas, Spark, Power BI, other platforms |
| Authentication | Managed by Databricks; no tokens to handle | Credential file / bearer token, or OIDC federation |
| What can be shared | Tables, views, volumes, notebooks, models | Tables and views (volumes, notebooks and models are Databricks-to-Databricks only) |
| Recipient governance | Data appears as a catalog; recipient grants access with Unity Catalog | Recipient handles access on their side |

```sql
CREATE SHARE retail_partner_share;
ALTER SHARE retail_partner_share ADD TABLE main.gold.weekly_sales;
CREATE RECIPIENT partner_west USING ID 'azure:westeurope:<recipient-metastore-uuid>';
GRANT SELECT ON SHARE retail_partner_share TO RECIPIENT partner_west;
```

Things to watch: **cross-region and cross-cloud egress costs** (cache or replicate for heavy readers), share only curated gold tables or views (not raw PII), and audit access through system tables. Existing Delta Sharing clients keep working after the rename.

**Follow-ups:**
- How would you share only some rows of a table with a partner?
- When would you copy data to the partner instead of sharing it?

**Difficulty:** Medium

---

### Q27: What is Lakehouse Federation, and when would you use it instead of ingesting the data?

**Answer:**
Lakehouse Federation lets you query data that lives **outside** Databricks through Unity Catalog, without building a pipeline first. Two kinds:
- **Query federation:** a **connection** (host and credentials) plus a **foreign catalog** for an external database such as SQL Server, Azure SQL, PostgreSQL, MySQL, Oracle, Snowflake or BigQuery. Filters and aggregations are **pushed down** to the source. Read-only.
- **Catalog federation:** Unity Catalog reads the external system's tables **directly from object storage** (for example, a legacy Hive metastore, AWS Glue or Snowflake-managed Iceberg tables). Only Databricks compute runs the query, which is usually cheaper and faster.

```sql
CREATE CONNECTION sqlserver_crm TYPE sqlserver
OPTIONS (host 'crm-db.example.com', port '1433',
         user secret('crm', 'user'), password secret('crm', 'password'));

CREATE FOREIGN CATALOG crm USING CONNECTION sqlserver_crm OPTIONS (database 'crm');

SELECT c.segment, SUM(o.amount)
FROM crm.dbo.customers c JOIN main.silver.orders o ON o.customer_id = c.customer_id
GROUP BY ALL;
```

| Use federation | Ingest instead (Lakeflow Connect, Auto Loader, ADF) |
|---|---|
| Exploration, proofs of concept, occasional reports | Heavy or frequent queries |
| Small reference tables joined to lake data | Large tables, history needed (SCD, time travel) |
| Data that can't be copied for policy reasons | Source can't take the extra query load |

Unity Catalog grants, lineage and auditing apply to foreign catalogs too.

**Follow-ups:**
- Why might a federated query hurt the source OLTP database?
- How would you move from a federated table to an ingested one without breaking reports?

**Difficulty:** Medium

---

### Q28: How does Databricks work with Apache Iceberg?

**Answer:**
Two main options:

1. **Delta tables with Iceberg reads** (formerly *UniForm*): the table is still written as Delta, but Databricks also writes Iceberg metadata, so Iceberg clients (Snowflake, Trino, BigQuery and others) can **read** it through Unity Catalog's **Iceberg REST catalog**. One copy of the data; writes stay in Databricks.
   ```sql
   ALTER TABLE main.gold.weekly_sales SET TBLPROPERTIES (
     'delta.columnMapping.mode' = 'name',
     'delta.enableIcebergCompatV2' = 'true',
     'delta.universalFormat.enabledFormats' = 'iceberg');
   ```
2. **Managed Iceberg tables** in Unity Catalog: real Iceberg tables (`USING iceberg`) that Databricks **and** external engines can read and write through the Iceberg REST catalog, with Unity Catalog governance and predictive optimization. They need Runtime 16.4 LTS or above. Iceberg format version 3 adds deletion vectors, `VARIANT` and row lineage.
   ```sql
   CREATE TABLE main.shared.events (event_id STRING, event_ts TIMESTAMP) USING iceberg;
   ```

There are also **foreign Iceberg tables**: Iceberg tables managed by another catalog (for example AWS Glue or Snowflake) that Unity Catalog can read through catalog federation.

How to choose: stay on **Delta** (optionally with Iceberg reads) if Databricks does nearly all the writing. Use **managed Iceberg** when several engines need to write to the same table, or your organization has standardized on Iceberg.

**Follow-ups:**
- What does the Iceberg REST catalog do, and why do external engines need it?
- What limitations apply when Iceberg clients read a Delta table with Iceberg reads enabled?

**Difficulty:** Hard

---

### Q29: How would you secure the network for an Azure Databricks workspace?

**Answer:**
Look at it in three parts: the classic compute plane, user access, and serverless.

**Classic compute (your VNet):**
- **VNet injection:** deploy the workspace into your own VNet (two subnets, host and container), so clusters sit inside your network and can use NSGs, route tables, firewalls and private DNS.
- **Secure cluster connectivity** ("no public IP"): cluster nodes get no public IPs and connect out to the control plane through a relay. This is the default and should stay on.
- Send outbound traffic through **Azure Firewall** or a NAT gateway, and reach ADLS, Key Vault and SQL through **private endpoints**.

**User and API access (front end):**
- **Private Link** for the front end (browser and REST API) and back end (compute to control plane), optionally with public network access turned off.
- **IP access lists** if public access must stay on. **Entra ID** with conditional access and MFA for sign-in.

**Serverless compute (Databricks' network):**
- **Network connectivity configurations (NCCs):** account-level objects that give serverless compute **private endpoints** to your storage and other Azure resources, or stable subnets to allow on storage firewalls.
- **Serverless egress control (network policies):** limit serverless outbound traffic to Unity Catalog locations plus the domains and storage accounts you list. Run it in dry-run mode first and check denied attempts in `system.access.outbound_network`.

Add **Unity Catalog** for data access (storage credentials through an **access connector** managed identity, not keys), and **customer-managed keys** if your policy needs them. Most of these features need the **Premium** plan.

**Follow-ups:**
- Why don't VNet injection rules apply to serverless compute?
- How do you let a serverless SQL warehouse reach an ADLS account that has its public endpoint disabled?

**Difficulty:** Hard

---

### Q30: How do you attribute Databricks costs, including serverless, to teams and jobs?

**Answer:**
1. **Tag everything:** custom tags on classic clusters, jobs, pipelines and SQL warehouses (for example `team`, `cost_center`), enforced with **cluster policies**.
2. **Serverless usage policies** (formerly *serverless budget policies*, in Public Preview as of November 2026): serverless workloads have no cluster to tag, so a usage policy assigned to a user or group adds its tags to every serverless notebook, job and pipeline they run.
3. **Query the billing system tables:** `system.billing.usage` has one row per usage record with the SKU, DBUs, tags (`custom_tags`) and the job, pipeline or warehouse it came from (`usage_metadata`). Join it with `system.billing.list_prices` to estimate cost:

```sql
SELECT u.custom_tags['team']              AS team,
       u.billing_origin_product            AS product,
       SUM(u.usage_quantity)               AS dbus,
       SUM(u.usage_quantity * p.pricing.default) AS est_list_cost
FROM system.billing.usage u
JOIN system.billing.list_prices p
  ON  u.sku_name   = p.sku_name
  AND u.usage_unit = p.usage_unit
  AND u.usage_end_time >= p.price_start_time
  AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
WHERE u.usage_date >= date_trunc('MONTH', current_date())
GROUP BY ALL
ORDER BY est_list_cost DESC;
```

4. **Per job:** group by `usage_metadata.job_id` and join to `system.lakeflow.jobs` for job names, to find the most expensive jobs.
5. **Act on it:** **budgets** with alerts on the account, dashboards per team, and regular reviews.

List prices aren't your negotiated prices, and DBUs don't include the Azure VM and storage costs of classic compute, which show up in Azure Cost Management.

**Follow-ups:**
- Which costs don't appear in `system.billing.usage`?
- How would you stop one team's ad hoc serverless use from blowing the monthly budget?

**Difficulty:** Medium

---

### Q31: Auto Loader, `COPY INTO`, streaming tables or Lakeflow Connect: how do you choose an ingestion method?

**Answer:**
| Method | What it is | Best for |
|---|---|---|
| **Lakeflow Connect** | Managed connectors (SaaS apps such as Salesforce or Workday, and databases such as SQL Server with CDC) | Sources with a supported connector, when you don't want to build or maintain ingestion code |
| **Auto Loader** (`cloudFiles`) | Incremental file ingestion with checkpoints, schema inference and evolution, rescued data | Files in cloud storage at scale (millions of files), schemas that change, continuous or scheduled loads |
| **Streaming tables** (SQL, `read_files`) | Auto Loader behind a SQL statement, in a pipeline or Databricks SQL | SQL-first teams; Databricks now suggests these instead of `COPY INTO` |
| **`COPY INTO`** | Idempotent SQL load; skips files it already loaded | Simple, occasional loads of thousands of files, or reloading a chosen set of files |
| **ADF / external tools** | Copy into the lake, then process in Databricks | On-premises sources through a self-hosted IR, or orchestration across many non-Databricks systems |

```sql
COPY INTO main.bronze.store_returns
FROM '/Volumes/main/raw/landing/returns/'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');
```

Rules of thumb: prefer **Lakeflow Connect** when a connector exists, **Auto Loader or streaming tables** for files, and `COPY INTO` only for small, simple loads. Auto Loader's benefits are covered in [real-world-asked/databricks.md Q6](../real-world-asked/databricks.md).

**Follow-ups:**
- Why does Auto Loader scale better than `COPY INTO` with millions of files?
- How would you reload one bad file with each method?

**Difficulty:** Medium

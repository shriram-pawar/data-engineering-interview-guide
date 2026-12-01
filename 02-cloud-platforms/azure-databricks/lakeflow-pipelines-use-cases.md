# Lakeflow Pipelines (formerly Delta Live Tables) — Use Cases, Implementation & Code

> **Last checked: November 2026** against the [Azure Databricks docs](https://learn.microsoft.com/en-us/azure/databricks/ldp/). Names: the product was **Delta Live Tables (DLT)**, then **Lakeflow Declarative Pipelines** (2025), and the docs now say **Lakeflow pipelines** or **Lakeflow Spark Declarative Pipelines**. `APPLY CHANGES` is now **`AUTO CDC`**. Old names still work in code.

## What it is
A Lakeflow pipeline is a set of **declared** tables and views (SQL or Python). You describe *what* each table should contain. Databricks works out the dependency graph, runs the steps in order, processes data **incrementally**, retries failures, tracks **data quality expectations**, and manages the compute (serverless or classic).

- **Streaming table:** each source row processed once. Use it for ingestion and append-only flows.
- **Materialized view:** always matches its query. Use it for joins, aggregates and gold tables.
- **Flow:** a write into a table. Several flows can feed one streaming table, and `AUTO CDC` flows apply change feeds.

It builds on the open-source **Apache Spark Declarative Pipelines** project. The Python API is `from pyspark import pipelines as dp`.

---

## Use Case 1: A medallion pipeline from JSON files to a gold table

**Scenario**: Order files (JSON) land in a volume all day. Build bronze → silver → gold with as little code as possible.

```sql
-- Bronze: incremental ingestion with Auto Loader behind read_files
CREATE OR REFRESH STREAMING TABLE bronze_orders
COMMENT 'Raw orders as delivered'
AS SELECT *,
          _metadata.file_path            AS source_file,
          current_timestamp()            AS ingested_at
FROM STREAM read_files('/Volumes/prod/bronze/landing/orders/', format => 'json');

-- Silver: typed, validated, deduplicated
CREATE OR REFRESH STREAMING TABLE silver_orders (
  CONSTRAINT has_order_id  EXPECT (order_id IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT valid_amount  EXPECT (amount >= 0)         ON VIOLATION DROP ROW
)
AS SELECT CAST(order_id AS BIGINT)        AS order_id,
          CAST(customer_id AS BIGINT)     AS customer_id,
          CAST(order_ts AS TIMESTAMP)     AS order_ts,
          CAST(amount AS DECIMAL(10,2))   AS amount,
          status
FROM STREAM bronze_orders;

-- Gold: business aggregate, kept up to date
CREATE OR REFRESH MATERIALIZED VIEW gold_daily_revenue
AS SELECT CAST(order_ts AS DATE) AS order_date,
          COUNT(*)               AS orders,
          SUM(amount)            AS revenue
FROM silver_orders
GROUP BY ALL;
```

The same pipeline in Python:

```python
from pyspark import pipelines as dp
from pyspark.sql import functions as F

@dp.table(comment="Raw orders as delivered")
def bronze_orders():
    return (spark.readStream.format("cloudFiles")
                 .option("cloudFiles.format", "json")
                 .load("/Volumes/prod/bronze/landing/orders/")
                 .withColumn("source_file", F.col("_metadata.file_path")))

@dp.table
@dp.expect_or_drop("has_order_id", "order_id IS NOT NULL")
@dp.expect_or_drop("valid_amount", "amount >= 0")
def silver_orders():
    return spark.readStream.table("bronze_orders").select(
        F.col("order_id").cast("bigint"), F.col("customer_id").cast("bigint"),
        F.col("order_ts").cast("timestamp"), F.col("amount").cast("decimal(10,2)"), "status")

@dp.materialized_view
def gold_daily_revenue():
    return (spark.read.table("silver_orders")
                 .groupBy(F.to_date("order_ts").alias("order_date"))
                 .agg(F.count("*").alias("orders"), F.sum("amount").alias("revenue")))
```

**Create and run it:** Jobs & Pipelines → **Create → ETL pipeline**, pick a target catalog and schema (for example `prod.sales`), add the file, and choose **serverless**. Use **triggered** mode for scheduled runs, or **continuous** mode for low latency.

---

## Use Case 2: Apply CDC from a source database as SCD Type 1 and Type 2

**Scenario**: Customer changes arrive from the CRM database as a change feed (`op` = `I`/`U`/`D`, `change_ts`), sometimes out of order. Keep a current table (SCD1) and a history table (SCD2).

```sql
CREATE OR REFRESH STREAMING TABLE bronze_customer_changes
AS SELECT * FROM STREAM read_files('/Volumes/prod/bronze/landing/crm_customers/', format => 'parquet');

-- SCD Type 1: one current row per customer
CREATE OR REFRESH STREAMING TABLE silver_customers;

CREATE FLOW customers_scd1 AS AUTO CDC INTO silver_customers
FROM STREAM bronze_customer_changes
KEYS (customer_id)
APPLY AS DELETE WHEN op = 'D'
SEQUENCE BY change_ts
COLUMNS * EXCEPT (op, change_ts)
STORED AS SCD TYPE 1;

-- SCD Type 2: full history with __START_AT / __END_AT columns
CREATE OR REFRESH STREAMING TABLE silver_customers_history;

CREATE FLOW customers_scd2 AS AUTO CDC INTO silver_customers_history
FROM STREAM bronze_customer_changes
KEYS (customer_id)
APPLY AS DELETE WHEN op = 'D'
SEQUENCE BY change_ts
COLUMNS * EXCEPT (op, change_ts)
STORED AS SCD TYPE 2
TRACK HISTORY ON * EXCEPT (last_login_ts);   -- don't create a new version for noisy columns
```

`SEQUENCE BY` makes late or out-of-order changes land correctly, which is the hard part of a hand-written `MERGE`. If a connector exists for the source (for example SQL Server), **Lakeflow Connect** can produce the change feed for you.

---

## Use Case 3: Quarantine bad rows instead of losing them

**Scenario**: The business wants bad orders kept for review, not silently dropped.

```sql
CREATE OR REFRESH STREAMING TABLE quarantine_orders
COMMENT 'Orders that failed silver rules'
AS SELECT *, current_timestamp() AS quarantined_at
FROM STREAM bronze_orders
WHERE order_id IS NULL OR amount < 0;
```

Keep the rules in silver (`DROP ROW`) and the inverse rules here in sync, for example by generating both from one list in Python:

```python
rules = {"has_order_id": "order_id IS NOT NULL", "valid_amount": "amount >= 0"}
quarantine_filter = " OR ".join(f"NOT ({r})" for r in rules.values())

@dp.table
@dp.expect_all_or_drop(rules)
def silver_orders_checked():
    return spark.readStream.table("bronze_orders")

@dp.table
def quarantine_orders_py():
    return spark.readStream.table("bronze_orders").where(quarantine_filter)
```

---

## Use Case 4: Monitor data quality from the event log

**Scenario**: Alert when more than 1% of rows fail an expectation.

Every pipeline writes an **event log** with run progress, lineage and expectation metrics. Query it with the `event_log()` function (or publish it to a Unity Catalog table in the pipeline settings):

```sql
SELECT timestamp,
       details:flow_progress.data_quality.expectations AS expectations
FROM event_log(TABLE(prod.sales.silver_orders))
WHERE event_type = 'flow_progress'
  AND details:flow_progress.data_quality IS NOT NULL
ORDER BY timestamp DESC;
```

Turn the result into a Databricks SQL alert, or a check task in the job that runs the pipeline.

---

## Best practices
- **Streaming tables for ingestion, materialized views for aggregates.** A streaming table never re-reads old rows, so it gives wrong totals if the source is updated.
- Avoid **full refresh** of streaming tables fed by sources with short retention (Kafka, Event Hubs). The old data can't be read again.
- Put rules in **expectations** and quarantine tables, and alert from the event log.
- Use **serverless** pipelines unless you need classic features. Use one pipeline per domain, not one huge pipeline for everything.
- Deploy pipelines with **Declarative Automation Bundles** (see [lakeflow-jobs-and-bundles-use-cases.md](lakeflow-jobs-and-bundles-use-cases.md)).

**Related questions:** [Databricks Q20–Q21](../../04-question-bank/databricks/databricks-interview-qa.md) · [CDC and SCD2 in real interviews](../../04-question-bank/real-world-asked/databricks.md)

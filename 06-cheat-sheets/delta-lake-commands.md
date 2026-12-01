# Delta Lake Commands — Cheat Sheet

Databricks SQL and PySpark, checked against the Databricks docs in November 2026. Table names are placeholders (`main.sales.orders`). Most commands also work in open-source Delta Lake; Databricks-only features are marked **(DBX)**.

## Create

```sql
CREATE TABLE main.sales.orders (
  order_id     BIGINT NOT NULL,
  customer_id  BIGINT,
  order_ts     TIMESTAMP,
  order_date   DATE GENERATED ALWAYS AS (CAST(order_ts AS DATE)),
  amount       DECIMAL(10,2),
  CONSTRAINT positive_amount CHECK (amount >= 0)
)
CLUSTER BY (customer_id, order_date);                       -- liquid clustering (or CLUSTER BY AUTO, DBX)

CREATE OR REPLACE TABLE main.sales.big_orders AS
SELECT * FROM main.sales.orders WHERE amount > 500;         -- CTAS

CREATE TABLE main.sales.orders_dev SHALLOW CLONE main.sales.orders;   -- metadata-only copy
CREATE TABLE backup.sales.orders   DEEP CLONE    main.sales.orders;   -- full copy
CONVERT TO DELTA parquet.`abfss://raw@mylake.dfs.core.windows.net/orders/`;   -- Parquet → Delta in place
```

## Write

```sql
INSERT INTO main.sales.orders (order_id, customer_id, order_ts, amount) VALUES (1, 10, current_timestamp(), 25.00);
INSERT OVERWRITE main.sales.daily SELECT ...;                               -- replace all rows
INSERT INTO main.sales.orders REPLACE WHERE order_date = '2026-03-01'
SELECT * FROM staging_orders WHERE order_date = '2026-03-01';               -- replace one slice (DBX SQL)
UPDATE main.sales.orders SET amount = 0 WHERE order_id = 1;
DELETE FROM main.sales.orders WHERE order_date < '2020-01-01';
```

```python
df.write.format("delta").mode("append").saveAsTable("main.sales.orders")
df.write.format("delta").mode("overwrite").option("replaceWhere", "order_date = '2026-03-01'").saveAsTable("main.sales.orders")
df.write.format("delta").mode("append").option("mergeSchema", "true").saveAsTable("main.sales.orders")   # add new columns
```

## MERGE (upsert, delete, SCD)

```sql
MERGE INTO main.sales.customers AS t
USING updates AS s
  ON t.customer_id = s.customer_id
WHEN MATCHED AND s.op = 'D'              THEN DELETE
WHEN MATCHED AND s.updated_at > t.updated_at THEN UPDATE SET *
WHEN NOT MATCHED AND s.op <> 'D'         THEN INSERT *
WHEN NOT MATCHED BY SOURCE AND t.is_active THEN UPDATE SET t.is_active = false;  -- rows missing from source
```

```python
from delta.tables import DeltaTable
(DeltaTable.forName(spark, "main.sales.customers").alias("t")
   .merge(updates.alias("s"), "t.customer_id = s.customer_id")
   .whenMatchedUpdateAll(condition="s.updated_at > t.updated_at")
   .whenNotMatchedInsertAll()
   .execute())
```

Rules: deduplicate the source first (one row per key), and add a date or partition filter to the `ON` clause to limit the files scanned.

## History, time travel, restore

```sql
DESCRIBE HISTORY main.sales.orders;                                  -- versions, operations, metrics
SELECT * FROM main.sales.orders VERSION AS OF 42;
SELECT * FROM main.sales.orders TIMESTAMP AS OF '2026-03-01 08:00';
RESTORE TABLE main.sales.orders TO VERSION AS OF 42;                 -- roll back
```

```python
spark.read.option("versionAsOf", 42).table("main.sales.orders")
```

## Maintenance

| Command | What it does |
|---|---|
| `OPTIMIZE t` | Compacts small files (and clusters, for liquid-clustered tables) |
| `OPTIMIZE t FULL` | Re-clusters all data after changing clustering keys (DBX) |
| `OPTIMIZE t ZORDER BY (col)` | Co-locates values (older tables without liquid clustering) |
| `VACUUM t` | Deletes unreferenced files older than the retention (default 7 days) |
| `VACUUM t DRY RUN` | Lists what would be deleted |
| `ANALYZE TABLE t COMPUTE STATISTICS FOR ALL COLUMNS` | Refreshes statistics for the optimizer |
| `REORG TABLE t APPLY (PURGE)` | Rewrites files to physically remove rows marked by deletion vectors |
| `ALTER TABLE t CLUSTER BY (a, b)` / `CLUSTER BY AUTO` / `CLUSTER BY NONE` | Change clustering keys |

On **Unity Catalog managed tables**, **predictive optimization** (DBX) runs `OPTIMIZE`, `VACUUM` and `ANALYZE` for you.

## Inspect

```sql
DESCRIBE DETAIL main.sales.orders;          -- location, format, numFiles, sizeInBytes, clustering columns
DESCRIBE EXTENDED main.sales.orders;        -- columns plus table properties
SHOW TBLPROPERTIES main.sales.orders;
SHOW CREATE TABLE main.sales.orders;
```

## Schema changes

```sql
ALTER TABLE main.sales.orders ADD COLUMNS (channel STRING COMMENT 'web, app or store');
ALTER TABLE main.sales.orders ALTER COLUMN channel SET NOT NULL;
ALTER TABLE main.sales.orders ADD CONSTRAINT valid_channel CHECK (channel IN ('web', 'app', 'store'));
ALTER TABLE main.sales.orders SET TBLPROPERTIES ('delta.columnMapping.mode' = 'name');   -- needed for rename/drop
ALTER TABLE main.sales.orders RENAME COLUMN channel TO sales_channel;
ALTER TABLE main.sales.orders DROP COLUMN sales_channel;
```

Changing a column's type usually means rewriting the table: `CREATE OR REPLACE TABLE ... AS SELECT CAST(...)`, or the newer **type widening** feature for safe changes such as `INT` → `BIGINT`.

## Change Data Feed

```sql
ALTER TABLE main.sales.customers SET TBLPROPERTIES ('delta.enableChangeDataFeed' = true);
SELECT * FROM table_changes('main.sales.customers', 15);          -- changes since version 15
-- _change_type: insert | update_preimage | update_postimage | delete
```

```python
spark.readStream.option("readChangeFeed", "true").table("main.sales.customers")
```

## Useful table properties

| Property | Purpose |
|---|---|
| `delta.enableChangeDataFeed` | Record row-level changes |
| `delta.enableDeletionVectors` | Faster deletes and updates; row-level concurrency |
| `delta.deletedFileRetentionDuration` | How long `VACUUM` keeps old files (default `interval 7 days`) |
| `delta.logRetentionDuration` | How long history is kept (default `interval 30 days`) |
| `delta.appendOnly` | Block updates and deletes |
| `delta.columnMapping.mode` = `name` | Allow column rename and drop |
| `delta.autoOptimize.optimizeWrite` / `autoCompact` | Fewer small files on write (DBX) |
| `delta.feature.variantType` = `supported` | Allow `VARIANT` columns |

## Streaming with Delta

```python
(spark.readStream.table("main.bronze.orders")
      .writeStream
      .option("checkpointLocation", "/Volumes/main/chk/silver_orders")   # one per query, never shared
      .trigger(availableNow=True)
      .toTable("main.silver.orders"))
```

## Gotchas
- Never `VACUUM ... RETAIN 0 HOURS` on a table that's being read or streamed. It breaks readers and time travel.
- `MERGE` fails if several source rows match one target row.
- Don't partition by high-cardinality columns. Use liquid clustering.
- Enabling deletion vectors, column mapping or `VARIANT` upgrades the table protocol, and old external readers may fail.

**Related:** [Databricks questions](../04-question-bank/databricks/databricks-interview-qa.md) · [Databricks questions from real interviews](../04-question-bank/real-world-asked/databricks.md)

# BigQuery Optimization — Cheat Sheet

Cost and performance tips, checked against the BigQuery docs in November 2026. Project and dataset names are placeholders (`my-project.freshcart`). For prices, see the [BigQuery pricing page](https://cloud.google.com/bigquery/pricing). They change by region and over time.

## How you pay

| Model | Billed on | Good for |
|---|---|---|
| **On-demand** | Bytes **scanned** by each query (first 1 TiB a month free) | Small or spiky workloads |
| **Capacity (editions: Standard, Enterprise, Enterprise Plus)** | **Slots** (compute) per hour, with autoscaling and optional commitments | Steady, heavy workloads; predictable cost |
| **Storage** | Logical (uncompressed) or **physical** (compressed) bytes, per dataset; data unchanged for 90 days costs about half (long-term) | Compressible data is often cheaper on physical billing |

On-demand: **scan less**. Editions: **use fewer slot-seconds**. Most tips below help both.

## Scan less data

| Do | Why |
|---|---|
| Select only the columns you need (no `SELECT *`) | Storage is columnar; you pay per column read |
| **Partition** big tables by a date/timestamp column (or ingestion time, or an integer range) | Filters on the partition column skip whole partitions |
| **Cluster** on columns used in filters and joins (up to 4) | Skips blocks within partitions |
| Set `require_partition_filter = TRUE` | Blocks accidental full scans |
| Filter on the partition column **directly** | `WHERE DATE(ts) = ...` on a `DATE(ts)`-partitioned table prunes; wrapping it in other functions or comparing to a subquery may not |
| Use the table **Preview** tab, not `SELECT * LIMIT 10` | Preview is free; `LIMIT` doesn't reduce the bytes scanned |
| Check the **dry run** estimate first | Shows bytes before you run |

```sql
CREATE TABLE `my-project.freshcart.orders_p`
PARTITION BY order_date
CLUSTER BY customer_id, status
OPTIONS (require_partition_filter = TRUE, partition_expiration_days = 730)
AS SELECT * FROM `my-project.freshcart.orders`;
```

```bash
bq query --use_legacy_sql=false --dry_run 'SELECT customer_id FROM `my-project.freshcart.orders_p` WHERE order_date = "2026-03-01"'
bq query --use_legacy_sql=false --maximum_bytes_billed=1000000000 '...'   # fail instead of scanning >1 GB
```

Partitioning vs clustering: partition when you mostly filter by date and partitions are large (aim for at least about 10 GB each, maximum 10,000 partitions). Cluster for high-cardinality filter columns. Small tables (under about 10 GB) often only need clustering.

## Faster queries

- **Filter early, aggregate before joining.** Reduce both sides of a join first.
- **Join order:** BigQuery's optimizer reorders joins, but put the largest table first if a query is slow.
- **Avoid self-joins for "previous row" logic.** Use window functions (`LAG`, `QUALIFY`).
- **Approximate functions** for big counts: `APPROX_COUNT_DISTINCT`, `APPROX_QUANTILES`, `APPROX_TOP_COUNT`.
- **`ORDER BY` only in the outermost query**, with `LIMIT` if possible. A large unlimited sort runs on fewer workers.
- **Avoid JavaScript UDFs** in hot paths. Use SQL UDFs or built-in functions.
- **Nested and repeated fields** (`ARRAY<STRUCT>`) instead of joining huge child tables. Read them with `UNNEST`.
- **`WITH` clauses aren't materialized.** A CTE referenced several times may be computed several times. Use a temp table in a script if it's expensive.
- **Search indexes** (`CREATE SEARCH INDEX`) speed up `SEARCH()` and point lookups on text and JSON. **Vector indexes** speed up `VECTOR_SEARCH`.

## Precompute

| Feature | Use |
|---|---|
| **Materialized views** | Repeated aggregations on a growing table; refreshed incrementally, and queries on the base table can be rewritten to use them automatically |
| **Scheduled queries / Dataform** | Build summary tables on a schedule |
| **BI Engine** | In-memory acceleration for dashboards (Looker Studio, Looker, others) |
| **Query results cache** | Identical queries within about 24 hours are free (no cache with non-deterministic functions such as `CURRENT_TIMESTAMP()`) |

```sql
CREATE MATERIALIZED VIEW `my-project.freshcart.mv_daily_orders`
PARTITION BY order_date
AS SELECT order_date, status, COUNT(*) AS orders
FROM `my-project.freshcart.orders`
GROUP BY order_date, status;
```

## Write and load cheaply

- **Batch loads** (`bq load`, `LOAD DATA`) from Cloud Storage are free; **streaming** (Storage Write API) costs per GB. Stream only when you need fresh data within seconds.
- Use **`MERGE`** with a partition filter in the `ON` clause to limit the partitions it rewrites.
- Replace one partition with a partition decorator (`table$20260301`) or `DELETE` + `INSERT` scoped to the date. Avoid rewriting the whole table.
- Set **table and partition expiration** for staging and temporary data.
- Use **physical storage billing** on datasets with well-compressed data.

## Find expensive queries

```sql
-- Top 20 queries by bytes billed in the last 7 days (change `region-us` to your region)
SELECT user_email,
       job_id,
       ROUND(total_bytes_billed / POW(1024, 4), 3) AS tib_billed,
       ROUND(total_slot_ms / 1000 / 3600, 2)       AS slot_hours,
       LEFT(query, 120)                            AS query_start
FROM `region-us`.INFORMATION_SCHEMA.JOBS
WHERE creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  AND job_type = 'QUERY'
  AND statement_type != 'SCRIPT'
ORDER BY total_bytes_billed DESC
LIMIT 20;
```

```sql
-- Which tables are biggest, and how much is long-term storage?
SELECT table_schema, table_name,
       ROUND(total_logical_bytes  / POW(1024, 3), 1) AS logical_gib,
       ROUND(total_physical_bytes / POW(1024, 3), 1) AS physical_gib,
       ROUND(long_term_logical_bytes / POW(1024, 3), 1) AS long_term_gib
FROM `region-us`.INFORMATION_SCHEMA.TABLE_STORAGE
ORDER BY total_logical_bytes DESC
LIMIT 20;
```

In the console, the **Execution details** tab of a job shows the stages, slot time, bytes shuffled and any spill. Look for one stage much slower than the rest (data skew) or huge shuffles (joins on unfiltered data).

## Guardrails

- **Custom quotas:** limit bytes scanned per day per user or per project.
- **`maximum_bytes_billed`** on scheduled and ad hoc queries.
- **Reservations and assignments** (editions) to separate ETL, BI and ad hoc work, with a maximum for autoscaling.
- **Budgets and alerts** in Cloud Billing, plus labels on jobs (`--label team:analytics`) for cost per team.

## Quick checklist for a slow or costly query

1. Dry run: how many bytes? Is the partition filter used?
2. `SELECT *`? Drop unused columns.
3. Filtering on the partition or cluster columns, directly?
4. Joins: filtered and aggregated first? Any accidental many-to-many explosion?
5. Execution details: skew, shuffle, spill?
6. Repeated query? Use a materialized view, a summary table or BI Engine.

**Related:** [BigQuery questions](../04-question-bank/gcp/bigquery-interview-qa.md) · [BigQuery use cases](../02-cloud-platforms/gcp/bigquery-use-cases.md) · [BigQuery sandbox practice](../07-practice-environments/bigquery-sandbox.md)

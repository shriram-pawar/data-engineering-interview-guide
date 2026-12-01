# BigQuery — Interview Question Bank

> Format: Question · Answer · Follow-ups · Difficulty

---

### Q1: What is BigQuery, and how is its architecture different from a traditional data warehouse?

**Moved:** this question was asked in real interviews, so its answer now lives in [`real-world-asked/gcp.md`](../real-world-asked/gcp.md).

---

### Q2: On-demand vs flat-rate (capacity) pricing — how do you choose?

**Answer:**
- **On-demand**: pay per byte of data scanned by each query (first 1 TB/month free). Good for unpredictable, spiky, or low-volume workloads.
- **Flat-rate / capacity (slots via reservations, now "editions")**: pay for a fixed or autoscaling pool of query-processing capacity regardless of bytes scanned. Good once query volume is high and predictable enough that the flat cost is cheaper than paying per-byte, and it gives predictable, budgetable spend.
Many teams start on-demand and move specific high-volume workloads/projects to a slot reservation once cost/usage patterns are clear.

**Follow-ups:**
- What are editions and autoscaling slots?
- How would you estimate monthly on-demand cost?

**Difficulty:** Medium

---

### Q3: What's the difference between partitioning and clustering, and how do you use both together?

**Moved:** this question was asked in real interviews, so its answer now lives in [`real-world-asked/gcp.md`](../real-world-asked/gcp.md).

---

### Q4: How do you prevent an accidental full table scan on a huge partitioned table?

**Answer:**
```sql
ALTER TABLE sales.orders
SET OPTIONS (require_partition_filter = TRUE);
```
This forces every query against the table to include a filter on the partitioning column, or BigQuery rejects the query outright — a safety net against a forgotten `WHERE` clause scanning years of data.

**Follow-ups:**
- What does `require_partition_filter` do?
- How do maximum-bytes-billed limits help?

**Difficulty:** Easy

---

### Q5: What are the different table types in BigQuery — native, external, and views (including materialized views)?

**Answer:**
- **Native tables**: data stored and managed by BigQuery itself (best performance, supports all features).
- **External tables**: query data that physically lives elsewhere (GCS, Bigtable, Drive) without loading it in — convenient, but generally slower and with some feature limitations versus native storage.
- **Views**: a saved query, re-run each time it's queried (no storage of results).
- **Materialized views**: a saved query whose results *are* precomputed/stored and incrementally refreshed — BigQuery can even transparently route a query against the base table to the materialized view if it's cheaper, without you rewriting the query.

**Follow-ups:**
- When does a materialized view refresh?
- What are the limitations of materialized views?

**Difficulty:** Medium

---

### Q6: How would you deduplicate rows in a BigQuery table?

**Moved:** this question was asked in real interviews, so its answer now lives in [`real-world-asked/sql.md`](../real-world-asked/sql.md).

---

### Q7: Explain `MERGE` and why it's preferred for upserts over separate DELETE + INSERT.

**Answer:**
`MERGE` lets you insert, update, and delete in a single atomic statement based on a join condition against a source — avoiding the race condition/partial-state risk of running separate DML statements, and it's usually cheaper (single scan/plan).
```sql
MERGE sales.orders T
USING staging.orders_incoming S
ON T.order_id = S.order_id
WHEN MATCHED THEN
  UPDATE SET T.amount = S.amount, T.updated_at = S.updated_at
WHEN NOT MATCHED THEN
  INSERT (order_id, amount, updated_at) VALUES (S.order_id, S.amount, S.updated_at);
```

**Follow-ups:**
- How does `MERGE` handle multiple source rows matching one target row?
- How do you limit the `MERGE` scan to recent partitions?

**Difficulty:** Medium

---

### Q8: What are the main ways to load data into BigQuery?

**Answer:**
- **Batch load** (`bq load`, console, or `LOAD DATA` SQL) from GCS files (CSV, JSON, Avro, Parquet, ORC) — free, but not instantaneous.
- **Streaming inserts** (`insertAll`/`tabledata.insertAll`, or the newer **Storage Write API**) — near-real-time, small cost per row, good for continuous event ingestion.
- **Query-based load**: `INSERT INTO ... SELECT`, `CREATE TABLE AS SELECT`, federated/external queries.
- **EL/ELT tools & connectors**: Dataflow, Datastream (CDC), Data Transfer Service (for SaaS sources), Dataproc/Spark connector.
The modern recommendation for high-throughput streaming is the **BigQuery Storage Write API** over the legacy streaming insert API (cheaper, exactly-once support, higher throughput).

**Follow-ups:**
- Batch loads are free — so what's charged with streaming?
- When would you use the Storage Write API?

**Difficulty:** Easy

---

### Q9: What's the difference between `WITH` (CTEs) and temporary tables in BigQuery, performance-wise?

**Answer:**
A `WITH` clause (CTE) is inlined into the query plan — if you reference the same CTE multiple times, BigQuery may (depending on the optimizer) recompute it more than once rather than materializing it automatically. For a genuinely expensive intermediate result reused several times, explicitly materializing it into a **temp table** (`CREATE TEMP TABLE` in a script, or a real staging table) guarantees it's computed once and reused, which can be significantly cheaper/faster than relying on CTE reuse.

**Follow-ups:**
- Are CTEs materialized in BigQuery?
- When would you use a temp table in a multi-statement script?

**Difficulty:** Medium

---

### Q10: How do you control who can see which rows/columns in a shared table?

**Answer:**
- **Column-level security**: tag sensitive columns with **policy tags** (via Data Catalog taxonomies); only users granted `Fine-Grained Reader` on that tag can see the real values, everyone else gets them nulled.
- **Row-level security**: `CREATE ROW ACCESS POLICY` to filter which rows a principal/group can see.
- **Authorized views/datasets**: expose a view to users who don't have direct access to the underlying base table(s), so they only ever see the view's (possibly filtered/joined/aggregated) output.
```sql
CREATE ROW ACCESS POLICY us_only ON sales.orders
GRANT TO ("group:us-analysts@company.com")
FILTER USING (region = 'US');
```

**Follow-ups:**
- How do row access policies work?
- How do policy tags provide column-level security?

**Difficulty:** Medium

---

### Q11: What is BigQuery ML, and when would you use it instead of exporting data to a separate ML platform?

**Answer:**
BigQuery ML lets you train and serve models (linear/logistic regression, k-means, boosted trees, time-series forecasting, even importing TensorFlow/ONNX models) directly with SQL, against data that's already in BigQuery. Best for teams that want fast iteration without building a data-export pipeline to a separate ML platform, or for relatively standard model types where SQL-based training is "good enough." For deep learning, large-scale custom architectures, or heavy feature engineering pipelines, a dedicated ML platform (Vertex AI, etc.) is usually still the better fit — and BigQuery ML integrates with Vertex AI for that handoff.

**Follow-ups:**
- Which model types does BigQuery ML support?
- How do you evaluate and predict with `ML.EVALUATE` and `ML.PREDICT`?

**Difficulty:** Medium

---

### Q12: Explain slots, and how query performance relates to them.

**Answer:**
A **slot** is a unit of BigQuery's query-execution compute (CPU + memory). Every query is broken into stages/shards that run in parallel across as many slots as are available/allocated. Under on-demand pricing, BigQuery dynamically allocates slots up to a project-level quota; under a reservation, you have a defined (or autoscaling) pool of slots shared across the queries assigned to that reservation. A query queuing or running slowly despite low data volume can indicate slot contention — visible in `INFORMATION_SCHEMA.JOBS` or the query execution details ("slot time consumed" vs actual elapsed time).

**Follow-ups:**
- What's slot contention?
- How do reservations and assignments work?

**Difficulty:** Medium

---

### Q13: How would you debug a BigQuery query that's slow or scanning way more data than expected?

**Moved:** this question was asked in real interviews, so its answer now lives in [`real-world-asked/gcp.md`](../real-world-asked/gcp.md).

---

### Q14: What's the difference between `INFORMATION_SCHEMA` and Cloud Logging/Cloud Monitoring, for observability on BigQuery usage?

**Answer:**
`INFORMATION_SCHEMA` views (`JOBS`, `TABLE_STORAGE`, `COLUMNS`, etc.) are **queryable SQL views inside BigQuery itself** — great for ad-hoc cost/usage analysis, finding expensive queries, or auditing schema. Cloud Logging/Monitoring capture BigQuery **audit logs and metrics** (job state changes, slot utilization over time, errors) for building dashboards/alerts outside of SQL, and for longer-term retention/export to a SIEM.

**Follow-ups:**
- Write a query to find the most expensive queries of the last 7 days.
- How would you attribute cost to teams using labels?

**Difficulty:** Medium

---

### Q15: How do scheduled queries differ from using Cloud Composer/Airflow to run BigQuery SQL on a schedule?

**Answer:**
**Scheduled queries** are built into BigQuery — simplest option for a single, self-contained SQL transformation that needs to run on a timer, with no dependency on other systems/tasks. **Composer/Airflow** (using `BigQueryInsertJobOperator` etc.) is the right choice once you need dependencies between multiple tasks, conditional branching, retries with custom logic, cross-system orchestration (e.g., "wait for a GCS file, then run this query, then trigger a Dataflow job"), or centralized monitoring/alerting across many workflows.

**Follow-ups:**
- When do scheduled queries become insufficient?
- How do you handle dependencies between scheduled queries?

**Difficulty:** Easy

---

### Q16: Explain `ARRAY`/`STRUCT` (nested/repeated fields) in BigQuery and why you'd model data this way instead of always normalizing into separate tables.

**Answer:**
BigQuery natively supports nested (`STRUCT`) and repeated (`ARRAY`) fields within a single row/column — e.g., an `orders` table where each row has an `items ARRAY<STRUCT<sku STRING, qty INT64>>` column, instead of a separate `order_items` table requiring a join. Because BigQuery is columnar and optimized for this, denormalizing this way often avoids expensive joins and matches how semi-structured source data (JSON from an API) naturally looks.
```sql
SELECT order_id, item.sku, item.qty
FROM sales.orders, UNNEST(items) AS item;
```

**Follow-ups:**
- How do you query an array with `UNNEST`?
- How does nesting reduce join cost?

**Difficulty:** Medium

---

### Q17: What are `EXTERNAL` tables and `BigLake` tables, and when would you use them over loading data natively?

**Answer:**
Both let you query data sitting in GCS without loading/copying it into BigQuery storage. Plain **external tables** are simplest, but don't get BigQuery's fine-grained row/column security or full performance optimizations. **BigLake tables** (BigLake is now called Lakehouse) extend external tables with BigQuery-grade governance (policy tags, row-level security) and consistent access across engines (BigQuery, Spark), making them the better choice when the data needs to stay in the lake but still be securely, consistently governed. Use native tables when you want maximum query performance and don't need to avoid duplicating storage.

**Follow-ups:**
- What does BigLake add over plain external tables?
- Can external tables be partitioned?

**Difficulty:** Medium

---

### Q18: How do you handle schema evolution (e.g., a new column appearing in incoming data) in BigQuery?

**Answer:**
- Loads support `--autodetect` (schema inference) and `--schema_update_option=ALLOW_FIELD_ADDITION` to let new nullable columns be added automatically during a load job.
- For `MERGE`/`INSERT` pipelines, add the column explicitly via `ALTER TABLE ... ADD COLUMN` ahead of time, coordinated with the pipeline change.
- New columns should generally be added as `NULLABLE` (not `REQUIRED`) so historical rows remain valid without backfilling every existing row.

**Follow-ups:**
- Which schema changes are allowed without recreating the table?
- How does `ALLOW_FIELD_ADDITION` work on load jobs?

**Difficulty:** Medium

---

### Q19: Coding: write a query to find, for each customer, their most recent order.

**Answer:**
```sql
SELECT customer_id, order_id, order_date, amount
FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date DESC) AS rn
  FROM sales.orders
)
WHERE rn = 1;
```

**Follow-ups:**
- How would you return the top 3 most recent orders instead?
- How would you handle two orders with the same timestamp?

**Difficulty:** Easy

---

### Q20: What cost-control mechanisms would you put in place for a team of analysts writing ad-hoc queries?

**Answer:**
- Set a **`maximum_bytes_billed`** per query (fails the query instead of running an unexpectedly huge scan).
- Set **custom cost controls / quotas** at the project or user level (daily bytes-billed limits).
- Encourage partitioned/clustered tables and `require_partition_filter` so accidental full scans are structurally harder.
- Move heavy, predictable workloads to a **flat-rate/autoscaling reservation** so cost is capped and predictable rather than per-query variable.
- Regularly review `INFORMATION_SCHEMA.JOBS` for the most expensive recurring queries and optimize/materialize them.

**Follow-ups:**
- How do custom quotas per user or project work?
- How do you alert on cost spikes?

**Difficulty:** Medium

---

### Q21: What is an authorized view, and when would you use one?

**Moved:** this question was asked in real interviews, so its answer now lives in [`real-world-asked/gcp.md`](../real-world-asked/gcp.md).

---

### Q22: How does time travel work in BigQuery, and how do you recover a deleted table?

**Answer:**
BigQuery keeps a table's history for a **time-travel window** (7 days by default, configurable per dataset between 2 and 7 days). Within that window you can query a past state:

```sql
SELECT *
FROM `mydataset.orders`
  FOR SYSTEM_TIME AS OF TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR);
```

To recover a **deleted** table, copy it from a point in time before the deletion using a snapshot decorator (milliseconds, here one hour ago):

```bash
bq cp mydataset.orders@-3600000 mydataset.orders_restored
```

After the time-travel window, data stays in **fail-safe** for another 7 days. It can't be queried there and can only be recovered through Google Cloud support. For longer-term protection, take **table snapshots** or copies on a schedule.

**Follow-ups:**
- How would you undo a bad `UPDATE` that ran 30 minutes ago?
- How does the time-travel window affect storage cost on the physical storage billing model?

**Difficulty:** Medium

---

### Q23: What are pseudo-columns in BigQuery?

**Answer:**
Pseudo-columns are system columns you can query but that aren't part of the table schema or `SELECT *`:

| Pseudo-column | Where | Use |
|---|---|---|
| `_PARTITIONTIME` / `_PARTITIONDATE` | Ingestion-time partitioned tables | Filter or select by the partition a row landed in |
| `_TABLE_SUFFIX` | Wildcard queries (`FROM \`mydataset.events_*\``) | Filter which sharded tables are read |
| `_FILE_NAME` | External tables over Cloud Storage | See which file each row came from |

```sql
SELECT _TABLE_SUFFIX AS day, COUNT(*) AS events
FROM `mydataset.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20240101' AND '20240107'
GROUP BY day;
```

Filtering on `_PARTITIONTIME` or `_TABLE_SUFFIX` prunes the data read, so it reduces cost.

**Follow-ups:**
- Why are date-sharded tables (`events_YYYYMMDD`) discouraged in favor of partitioned tables?
- How would you include `_PARTITIONTIME` in the output of a query?

**Difficulty:** Easy

---

### Q24: What's the difference between `COUNT(DISTINCT)` and `APPROX_COUNT_DISTINCT()` in BigQuery?

**Answer:**
- **`COUNT(DISTINCT col)`** returns the **exact** number of unique values, but needs to track every distinct value, so it's slow and memory-heavy on huge tables.
- **`APPROX_COUNT_DISTINCT(col)`** uses the **HyperLogLog++** algorithm to estimate the count with a small error (typically under about 1%), much faster and cheaper.

```sql
SELECT COUNT(DISTINCT user_id)        AS exact_users,
       APPROX_COUNT_DISTINCT(user_id) AS approx_users
FROM `my-project.analytics.events`;
```

Use the approximate version for dashboards, exploration and trend metrics on large data; use the exact count for billing, finance or anything audited. For reusable rollups, store HLL sketches (`HLL_COUNT.INIT` / `HLL_COUNT.MERGE`), so distinct counts can be combined across days without rescanning.

**Follow-ups:**
- Why can't you add up daily distinct counts to get a weekly distinct count?
- How do HLL sketches help with that?

**Difficulty:** Easy

---

### Q25: What are BigQuery continuous queries, and when would you use one?

**Answer:**
A continuous query is a SQL statement that **keeps running** and processes rows as they're added to a table, instead of running once over a snapshot. Results go to a BigQuery table, an Apache Iceberg managed table, a **Pub/Sub** topic, **Bigtable** or **Spanner**.

```sql
-- Send every large new order to Pub/Sub as it lands
EXPORT DATA
  OPTIONS (format = 'CLOUD_PUBSUB',
           uri = 'https://pubsub.googleapis.com/projects/my-project/topics/large-orders')
AS (
  SELECT TO_JSON_STRING(STRUCT(order_id, customer_id, order_total, order_ts)) AS message
  FROM APPENDS(TABLE `my-project.freshcart.orders`, CURRENT_TIMESTAMP() - INTERVAL 10 MINUTE)
  WHERE order_total > 500
);
```

`APPENDS` sets where processing starts and reads only newly appended rows. For Pub/Sub exports, `CHANGES` can be used instead to see updates and deletes too.

What you need:
- An **Enterprise or Enterprise Plus reservation** with a `CONTINUOUS` assignment. On-demand billing doesn't work.
- The query started with the continuous option (`bq query --continuous=true`, or `continuous: true` in the API), usually running as a service account.

Good fits: reverse ETL (pushing alerts or scored rows to Pub/Sub or Bigtable for an app), filtering or enriching streaming data into another table, and calling `AI.*` functions on each new row. Not a good fit: heavy stateful logic across long windows, or replacing a whole Dataflow pipeline; check the docs for which joins and aggregations are currently supported.

Operations: the job fails if it falls more than 48 hours behind, and `APPENDS` can only start within the table's time-travel window. To restart after a failure, rerun from the last processed timestamp.

**Follow-ups:**
- How would you restart a failed continuous query without reprocessing or skipping rows?
- When would you still choose Dataflow over a continuous query?

**Difficulty:** Medium

---

### Q26: What's the difference between the BigQuery editions, and how do you choose one?

**Answer:**
For on-demand versus capacity pricing and how reservations work, see Q2 above and [Q21 in real-world-asked](../real-world-asked/gcp.md). This question is about which **edition** to buy once you use capacity pricing.

| | Standard | Enterprise | Enterprise Plus |
|---|---|---|---|
| Aimed at | Ad-hoc, dev and test | Most production workloads | Mission-critical or regulated workloads |
| Capacity | Autoscaling only, up to 1,600 slots per reservation | Baseline plus autoscaling | Baseline plus autoscaling |
| Commitments (1 or 3 years) | No | Yes | Yes |
| Row/column-level security, data masking | No | Yes | Yes |
| BigQuery ML, continuous queries | No | Yes | Yes |
| Customer-managed encryption keys (CMEK) | No | Yes | Yes |
| Monthly uptime objective | 99.9% | 99.99% | 99.99% |
| Managed disaster recovery, Assured Workloads | No | No | Yes |

How autoscaling works: you set a **baseline** (always on, always billed) and a **maximum**. BigQuery adds slots in steps when queries need them and bills per second (with a one-minute minimum). Committed slots are cheaper than pay-as-you-go autoscale slots, so commit to your steady load and let autoscaling cover peaks.

How to choose:
- Need policy tags, row access policies, BigQuery ML or continuous queries → at least **Enterprise**.
- Need cross-region managed DR or compliance controls (for example FedRAMP) → **Enterprise Plus**.
- Otherwise **Standard** is the cheapest per slot.

You can mix editions: different reservations (for example ETL on Enterprise, a sandbox on Standard) in the same organization. Feature lists change, so check the editions page before buying.

**Follow-ups:**
- How would you size the baseline for a reservation from `INFORMATION_SCHEMA.JOBS`?
- Can a project on one edition use idle slots from another edition's reservation?

**Difficulty:** Medium

---

### Q27: What are Apache Iceberg managed tables in BigQuery, and when would you use them instead of native tables?

**Answer:**
Apache Iceberg managed tables (formerly *BigLake tables for Apache Iceberg in BigQuery*) are tables that **BigQuery manages** but whose data is stored as **Parquet files in your Cloud Storage bucket**, with **Iceberg** metadata. BigQuery handles writes, compaction and optimization, while other engines (Spark, Flink, Trino) can read the same files through the Iceberg format.

```sql
CREATE TABLE `my-project.freshcart.orders_iceberg` (
  order_id STRING,
  customer_id STRING,
  order_total NUMERIC,
  order_ts TIMESTAMP
)
CLUSTER BY customer_id
WITH CONNECTION `my-project.us.lake-connection`
OPTIONS (
  file_format = 'PARQUET',
  table_format = 'ICEBERG',
  storage_uri = 'gs://my-bucket/iceberg/orders'
);
```

| | Native table | Iceberg managed table | External / BigLake Iceberg table |
|---|---|---|---|
| Who writes | BigQuery | **BigQuery only** | Another engine (Spark etc.) |
| Storage | BigQuery-managed | Your bucket, open format | Your bucket, open format |
| DML, streaming writes | Yes | Yes | Read-only from BigQuery (or limited) |
| Other engines can read | Through the Storage Read API | Yes, as Iceberg files | Yes |

Use them when data must stay in **open files you own** (no lock-in, multi-engine reads) but you still want BigQuery's DML, streaming, security and automatic maintenance.

Limits: other engines must not write to the files directly, because that makes the table unreadable in BigQuery. Some operations, such as copy, clone, snapshot, rename and `TRUNCATE`, aren't supported.

Naming note: in April 2026 Google renamed BigLake to **Lakehouse** (BigLake metastore became the Lakehouse runtime catalog), so newer docs use both names.

**Follow-ups:**
- How would Spark on Dataproc read these tables?
- What would you choose if Spark needs to write the same table?

**Difficulty:** Hard

---

### Q28: What are BigQuery's AI functions (`AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.GENERATE`), and how do you keep their cost under control?

**Answer:**
They call a Gemini model from SQL, row by row, so unstructured text (reviews, tickets, descriptions) can be filtered, labeled or ranked without leaving BigQuery.

| Function | Returns | Typical place |
|---|---|---|
| `AI.IF(prompt)` | BOOL | `WHERE` or `JOIN ... ON` with a condition in plain language |
| `AI.CLASSIFY(input, categories => [...])` | The best category (or several, in multi mode) | `SELECT`, `GROUP BY` |
| `AI.SCORE(prompt)` | FLOAT64 score | `ORDER BY` for ranking |
| `AI.GENERATE(prompt)` | Generated text or structured output | Free-form extraction or summaries |

```sql
SELECT
  review_id,
  AI.CLASSIFY(review_text, categories => ['delivery', 'product quality', 'price', 'other']) AS topic
FROM `my-project.freshcart.product_reviews`
WHERE review_date = CURRENT_DATE() - 1              -- normal filters run first
  AND AI.IF(('This review asks for a refund: ', review_text));
```

`AI.IF`, `AI.CLASSIFY` and `AI.SCORE` are **managed** functions: BigQuery writes the underlying prompt and tunes it for cost and quality. Use `AI.GENERATE` when you need full control of the prompt, model and output schema. A `connection_id` can be passed; without one, the query runs with your own user credentials.

Cost and reliability:
- **Filter first:** partition and plain `WHERE` filters cut the rows sent to the model. BigQuery also evaluates non-AI filters before `AI.IF`.
- **Test on a sample** (`LIMIT`, `TABLESAMPLE`) before running on the full table.
- **Store results** in a table instead of calling the model again on every dashboard refresh.
- **Optimized mode** for `AI.IF` and `AI.CLASSIFY` trains a small local model on a sample and calls the LLM much less.
- **`max_error_ratio`** lets a query succeed when a few rows fail (quota, timeouts). Failed rows return NULL, so count them.
- Set budget alerts and quotas, and watch model and token costs separately from slot or bytes cost.

**Follow-ups:**
- How would you check that `AI.CLASSIFY` labels are accurate enough to use in a report?
- When would a fine-tuned or rule-based approach beat an LLM call per row?

**Difficulty:** Medium

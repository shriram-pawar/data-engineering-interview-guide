# BigQuery practice with the free sandbox

> **Last checked: November 2026.**

The BigQuery sandbox lets you use BigQuery with only a Google account, with no credit card and no billing account. It's the best way to practice BigQuery-specific SQL (`QUALIFY`, `UNNEST`, `PIVOT`, date functions) and to query Google's public datasets.

**Launch:** [console.cloud.google.com/bigquery](https://console.cloud.google.com/bigquery) (BigQuery Studio) · Official docs: [BigQuery sandbox](https://docs.cloud.google.com/bigquery/docs/sandbox)

> **Important: the sandbox blocks DML** (`INSERT`, `UPDATE`, `DELETE`, `MERGE`). That's why this repo has a sandbox version of the FreshCart schema, [`practice-schema-bigquery-sandbox.sql`](../03-code/sql/practice-schema-bigquery-sandbox.sql), which creates the same tables and rows without `INSERT`. The regular [`practice-schema-bigquery.sql`](../03-code/sql/practice-schema-bigquery.sql) fails in the sandbox with a `billingNotEnabled` error.

---

## Don't have an account?

You need a free Google account (Gmail or any email address registered as a Google account):

1. Go to [accounts.google.com/signup](https://accounts.google.com/signup) and follow the steps.
2. You **don't** need to sign up for a Google Cloud free trial, and you don't need to enter a credit card. The sandbox needs neither.

## First-time setup

Steps from the [official sandbox guide](https://docs.cloud.google.com/bigquery/docs/sandbox):

1. Open [BigQuery Studio](https://console.cloud.google.com/bigquery) and sign in with your Google account.
2. On the welcome page, select your **country**, tick the **Terms of Service** box, and click **Agree and continue**.
3. Click **Create project**. Enter a project name (for example `de-practice`), leave **Organization** as **No organization**, and click **Create**.
4. You're back in BigQuery with a **sandbox** notice at the top. That notice means billing isn't enabled and you're on the free sandbox.

> Google may suggest a free trial or billing upgrade. You can ignore it for everything in this repo.

## Hello world

Click **+** (new query tab), paste this and click **Run**:

```sql
SELECT 'hello, bigquery' AS greeting, CURRENT_DATE() AS today;
```

This query reads no table data, so it processes 0 bytes.

**Try a public dataset.** Google hosts free sample tables in the `bigquery-public-data` project ([public datasets](https://docs.cloud.google.com/bigquery/public-data)). For example, the most common words across Shakespeare's works:

```sql
SELECT word, SUM(word_count) AS uses
FROM `bigquery-public-data.samples.shakespeare`
WHERE LENGTH(word) > 4
GROUP BY word
ORDER BY uses DESC
LIMIT 10;
```

Before you run any query, check the estimate at the top right of the editor ("This query will process X MB"). It counts against your free 1 TiB a month.

## Run this repo's SQL

1. **Load the FreshCart tables.** Open [`03-code/sql/practice-schema-bigquery-sandbox.sql`](../03-code/sql/practice-schema-bigquery-sandbox.sql), click **Raw**, copy everything, paste it into a new query tab, and click **Run**. BigQuery runs it as a multi-statement query. It creates a `freshcart` dataset with 10 tables. You'll find them in the **Explorer** panel under your project.
2. **Check it worked:**

   ```sql
   SELECT region, COUNT(*) AS customers
   FROM freshcart.customers
   GROUP BY region
   ORDER BY region;
   ```

   Expected: `East`, `North`, `South` and `West`, each with `2`.
3. **Practice.** Problems are in [`04-question-bank/sql/sql-coding-questions.md`](../04-question-bank/sql/sql-coding-questions.md). BigQuery answers are in [`03-code/sql/practice-solutions-bigquery.sql`](../03-code/sql/practice-solutions-bigquery.sql), and problems marked `[BigQuery-specific]` use syntax that differs from standard SQL. To run one solution, highlight it in the editor and click **Run**, which runs only the highlighted text.

Have billing enabled? Then the original [`practice-schema-bigquery.sql`](../03-code/sql/practice-schema-bigquery.sql) works as well. Both files create identical data.

---

## Free-tier limits

From the [official sandbox page](https://docs.cloud.google.com/bigquery/docs/sandbox):

- **10 GiB of storage, lifetime.** Deleting data doesn't give it back. FreshCart uses only a few KB.
- **1 TiB of query processing a month,** the same as the BigQuery free tier.
- **Tables, views and partitions expire after 60 days.** Re-run the sandbox schema script to recreate FreshCart.
- **Not supported:** streaming data, **DML** (`INSERT`/`UPDATE`/`DELETE`/`MERGE`), continuous queries, the BigQuery Data Transfer Service, and edition-only features. Trying them returns `billingNotEnabled`.

## Common errors

| Error | Cause and fix |
|---|---|
| `billingNotEnabled: Billing has not been enabled for this project` | You ran a DML statement (`INSERT`, `UPDATE`, `DELETE`, `MERGE`) or another unsupported feature. Use [`practice-schema-bigquery-sandbox.sql`](../03-code/sql/practice-schema-bigquery-sandbox.sql), and rewrite DML practice as `CREATE OR REPLACE TABLE ... AS SELECT`. |
| `Access Denied: ... requires bigquery.jobs.create` (or `User does not have bigquery.jobs.create permission in project ...`) | The query is running in a project you don't own. This usually happens when you're signed in with a work or school account, or when the project picker at the top shows someone else's project (for example `bigquery-public-data`). Sign in with a personal Google account, create or select your own project from the project picker, then run the query again. |
| `Not found: Dataset <project>:freshcart` | The schema script hasn't run yet, it ran in a different project (check the project picker at the top), or the tables expired after 60 days. Run the sandbox schema script again. |
| `Table name "customers" missing dataset while no default dataset is set` | Prefix tables with the dataset: `freshcart.customers`. The BigQuery solutions already do. |
| `Dataset ... was not found in location ...` | The query and the dataset are in different regions. Under **More → Query settings**, set the location to **Automatic**, or pick the dataset's location. |
| Query processes far more data than expected | `LIMIT` doesn't reduce the bytes BigQuery scans. Select fewer columns, and use partitioned public tables with a filter on the partition column. Check the estimate before you click **Run**. |
| `Quota exceeded` | You've used your free 1 TiB of processing this month. Wait until next month, or stick to small tables like FreshCart. |

---

**Tested for this guide (November 2026):** `practice-schema-bigquery-sandbox.sql` was generated from `practice-schema-bigquery.sql` by [`scripts/build_bigquery_sandbox_sql.py`](../scripts/build_bigquery_sandbox_sql.py). It was checked locally: it parses as BigQuery SQL with [sqlglot](https://github.com/tobymao/sqlglot) (11 statements), it has all 10 tables with the same 128 rows as the original, and it contains no DML. **Not tested:** running anything in BigQuery itself (sign-up, sandbox setup, the schema script, the solutions, the public dataset query). Those steps follow the official Google Cloud docs.

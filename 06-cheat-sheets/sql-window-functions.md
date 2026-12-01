# SQL Window Functions — Cheat Sheet

Examples use the FreshCart practice schema ([`03-code/sql/practice-schema.sql`](../03-code/sql/practice-schema.sql)), so you can run them in [DuckDB](../07-practice-environments/sql-duckdb.md). BigQuery differences are noted next to each one.

## Syntax

```sql
function(args) OVER (
  PARTITION BY col          -- restart the calculation for each group (optional)
  ORDER BY col              -- order inside the group (needed for ranking, LAG/LEAD, running totals)
  ROWS BETWEEN <start> AND <end>   -- frame: which rows around the current one (optional)
)
```

A window function **keeps every row**, unlike `GROUP BY`, which collapses rows. It runs **after** `WHERE`, `GROUP BY` and `HAVING`, so you can't filter on it in `WHERE`. Use `QUALIFY` or a subquery.

## Functions at a glance

| Group | Function | Returns |
|---|---|---|
| Ranking | `ROW_NUMBER()` | 1, 2, 3, 4 (always unique) |
| | `RANK()` | 1, 2, 2, 4 (ties share a rank, then gap) |
| | `DENSE_RANK()` | 1, 2, 2, 3 (ties share a rank, no gap) |
| | `NTILE(n)` | Bucket number 1..n |
| | `PERCENT_RANK()`, `CUME_DIST()` | Relative position, 0–1 |
| Offset | `LAG(col, n, default)` / `LEAD(col, n, default)` | Value n rows before / after |
| | `FIRST_VALUE(col)` / `LAST_VALUE(col)` / `NTH_VALUE(col, n)` | Value from the frame |
| Aggregate | `SUM`, `AVG`, `COUNT`, `MIN`, `MAX` | Running or group totals |

## Frames

| Frame | Meaning |
|---|---|
| *(none, with `ORDER BY`)* | `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`: running total, **ties included together** |
| *(none, no `ORDER BY`)* | The whole partition |
| `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` | Running total, row by row |
| `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` | Last 7 rows (moving average) |
| `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING` | Whole partition (needed for a correct `LAST_VALUE`) |
| `RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW` | Last 7 **calendar days**, even with gaps (DuckDB, PostgreSQL) |

**Gotcha:** `LAST_VALUE(x) OVER (ORDER BY d)` returns the *current* row's value with the default frame. Add `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING`.

## Patterns

**Latest row per group (deduplicate)**
```sql
SELECT *
FROM orders
QUALIFY ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date DESC, order_id DESC) = 1;
```
`QUALIFY` works in DuckDB, BigQuery, Databricks and Snowflake. Not in PostgreSQL or SQL Server, where you wrap it in a subquery and filter `WHERE rn = 1`.

**Top N per group**
```sql
SELECT category, name, weight_kg
FROM products
QUALIFY DENSE_RANK() OVER (PARTITION BY category ORDER BY weight_kg DESC) <= 2;
```

**Running total and share of total**
```sql
WITH order_totals AS (
  SELECT o.customer_id, o.order_id, o.order_date,
         SUM(oi.quantity * oi.unit_price) AS order_total
  FROM orders o JOIN order_items oi USING (order_id)
  WHERE o.status = 'delivered'
  GROUP BY ALL
)
SELECT *,
       SUM(order_total) OVER (PARTITION BY customer_id ORDER BY order_date, order_id
                              ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_total,
       ROUND(order_total / SUM(order_total) OVER (PARTITION BY customer_id), 3) AS share_of_customer
FROM order_totals
ORDER BY customer_id, order_date;
```
BigQuery: `GROUP BY ALL` and `USING` work. Cast to `FLOAT64` if you need the share as a float.

**Change from the previous row**
```sql
SELECT product_id, valid_from, price,
       price - LAG(price) OVER (PARTITION BY product_id ORDER BY valid_from) AS price_change
FROM price_history;
```

**Moving average (last 3 rows)**
```sql
SELECT run_date,
       AVG(CASE WHEN status = 'success' THEN 1.0 ELSE 0 END)
         OVER (ORDER BY run_date ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS success_rate_3_runs
FROM pipeline_runs;
```

**Gaps and islands (streaks of consecutive days)**
```sql
WITH flagged AS (
  SELECT run_date, status,
         run_date - CAST(ROW_NUMBER() OVER (PARTITION BY status ORDER BY run_date) AS INT) AS grp
  FROM pipeline_runs
)
SELECT status, MIN(run_date) AS streak_start, MAX(run_date) AS streak_end, COUNT(*) AS days
FROM flagged
GROUP BY status, grp
ORDER BY streak_start;
```
BigQuery: `DATE_SUB(run_date, INTERVAL ROW_NUMBER() OVER (...) DAY)`. You can't subtract an integer from a `DATE` directly.

**Running sum that stops at a limit (load a van up to 1,000 kg)**
```sql
SELECT package_id, load_order, weight_kg,
       SUM(weight_kg) OVER (ORDER BY load_order) AS cumulative_kg
FROM van_queue
QUALIFY SUM(weight_kg) OVER (ORDER BY load_order) <= 1000;
```

**Named window (reuse a definition)**
```sql
SELECT employee_id, team, salary,
       RANK()      OVER w AS salary_rank,
       AVG(salary) OVER (PARTITION BY team) AS team_avg
FROM employees
WINDOW w AS (PARTITION BY team ORDER BY salary DESC);
```

## Dialect differences

| Feature | DuckDB / Databricks | BigQuery | PostgreSQL |
|---|---|---|---|
| `QUALIFY` | Yes | Yes (if you get "QUALIFY clause must be used in conjunction with WHERE or GROUP BY or HAVING", add `WHERE TRUE`) | No |
| `RANGE` with date intervals | Yes | Only numeric `RANGE` (use `UNIX_DATE(d)` as the order key) | Yes |
| `IGNORE NULLS` in `LAST_VALUE` / `LAG` | Yes | Yes (in `FIRST_VALUE`/`LAST_VALUE`/`NTH_VALUE`) | No (`LAG` has no `IGNORE NULLS`) |
| Named `WINDOW` clause | Yes | Yes | Yes |
| Date minus integer | Yes (DuckDB) | No; use `DATE_SUB` | Yes |

## Interview reminders
- `ROW_NUMBER` for "exactly one per group", `DENSE_RANK` for "top N including ties".
- Always add a **tiebreaker** to `ORDER BY` (`order_id`), or results can change between runs.
- `COUNT(*) OVER ()` gives the total row count on every row, which is handy for percentages.
- Window functions can't be nested. Compute in a CTE first, then window over the result.

**Practice:** [FreshCart SQL problems](../04-question-bank/sql/sql-coding-questions.md) · [Advanced SQL questions](../04-question-bank/sql/advanced-sql-interview-qa.md)

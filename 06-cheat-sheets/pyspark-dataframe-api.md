# PySpark DataFrame API — Cheat Sheet

Works with PySpark 3.5 and 4.x, on Databricks (including serverless / Spark Connect) or locally ([practice setup](../07-practice-environments/pyspark.md)).

```python
from pyspark.sql import SparkSession, functions as F, Window
from pyspark.sql.types import StructType, StructField, StringType, IntegerType, DecimalType
spark = SparkSession.builder.getOrCreate()          # already defined as `spark` on Databricks
```

## Read and write

```python
# Explicit schema (DDL string) — faster and safer than inferSchema
orders = (spark.read.format("csv")
          .option("header", True)
          .schema("order_id INT, customer_id INT, order_date DATE, status STRING")
          .load("/Volumes/main/raw/landing/orders/"))

events = spark.read.json("/data/events/")                       # one JSON object per line
nested = spark.read.option("multiLine", True).json("/data/api_dump.json")
items  = spark.read.parquet("/data/order_items/")
tbl    = spark.read.table("main.silver.orders")                  # or spark.table(...)

(orders.write.mode("overwrite")                                  # append | overwrite | error | ignore
       .partitionBy("order_date")
       .format("delta").saveAsTable("main.bronze.orders"))

# Overwrite only one day, not the whole table (Delta)
(orders.where("order_date = '2026-03-01'").write.format("delta").mode("overwrite")
       .option("replaceWhere", "order_date = '2026-03-01'").saveAsTable("main.bronze.orders"))
```

## Select, rename, filter

```python
df = (orders
      .select("order_id", "customer_id", F.col("order_date").alias("dt"))
      .withColumn("year", F.year("dt"))
      .withColumns({"is_2026": F.col("year") == 2026, "src": F.lit("pos")})   # Spark 3.3+
      .withColumnRenamed("dt", "order_dt")
      .filter((F.col("year") >= 2025) & F.col("customer_id").isNotNull())    # & | ~, with brackets
      .where("customer_id IN (1, 2, 3)")                                      # SQL string also works
      .drop("src"))

df.selectExpr("order_id", "CAST(customer_id AS STRING) AS cust")
```

## Conditions and NULLs

```python
F.when(F.col("amount") >= 100, "large").when(F.col("amount") >= 20, "medium").otherwise("small")
F.coalesce("email", "backup_email", F.lit("unknown"))
df.fillna({"status": "unknown", "quantity": 0})
df.dropna(subset=["order_id"])
F.col("status").isin("delivered", "cancelled")
F.col("a").eqNullSafe(F.col("b"))           # NULL-safe equality (<=> in SQL)
```

## Aggregate

```python
(items.groupBy("order_id")
      .agg(F.sum(F.col("quantity") * F.col("unit_price")).alias("order_total"),
           F.countDistinct("product_id").alias("distinct_products"),
           F.collect_list("product_id").alias("products"),
           F.max_by("product_id", "quantity").alias("top_product"))     # Spark 3.3+
      .filter("order_total > 50"))                                      # HAVING

df.groupBy("region").pivot("status", ["delivered", "cancelled"]).count()   # list values = faster
```

## Joins

```python
orders.join(customers, "customer_id")                         # inner, shared column kept once
orders.join(customers, on="customer_id", how="left")
orders.join(customers, orders.customer_id == customers.customer_id, "left_anti")   # orders with no customer
orders.join(F.broadcast(small_dim), "product_id")             # force a broadcast join
```

| `how` | Keeps |
|---|---|
| `inner` | Matches only |
| `left` / `right` / `full` | All rows of one or both sides |
| `left_semi` | Left rows that have a match (no right columns) — like `EXISTS` |
| `left_anti` | Left rows with **no** match — like `NOT EXISTS` |
| `cross` | Every combination (careful) |

## Window functions

```python
w = Window.partitionBy("customer_id").orderBy(F.col("order_date").desc(), F.col("order_id").desc())

latest = (orders.withColumn("rn", F.row_number().over(w))
                .filter("rn = 1").drop("rn"))

running = Window.partitionBy("customer_id").orderBy("order_date") \
                .rowsBetween(Window.unboundedPreceding, Window.currentRow)
df.withColumn("running_total", F.sum("order_total").over(running)) \
  .withColumn("prev_total", F.lag("order_total", 1).over(Window.partitionBy("customer_id").orderBy("order_date")))
```

## Dates and strings

```python
F.to_date("ts"); F.to_timestamp("s", "yyyy-MM-dd HH:mm:ss"); F.date_format("ts", "yyyy-MM")
F.date_add("d", 7); F.datediff("end", "start"); F.months_between("end", "start")
F.date_trunc("month", "ts"); F.current_date(); F.from_utc_timestamp("ts", "Europe/Amsterdam")

F.lower("s"); F.trim("s"); F.split("s", r"\|"); F.regexp_extract("s", r"(\d+)", 1)
F.regexp_replace("phone", r"[^0-9]", ""); F.concat_ws("-", "a", "b"); F.substring("s", 1, 3)
```

## Nested data (arrays, structs, maps, JSON)

```python
df.select("order_id", F.explode("items").alias("item"))            # one row per array element
df.select("order_id", F.explode_outer("items").alias("item"))      # keep rows with empty/NULL arrays
df.select("item.sku", "item.qty")                                   # struct fields
df.select("order_id", F.posexplode("items"))                       # with position

schema = "sku STRING, qty INT"
df.withColumn("parsed", F.from_json("payload", schema))            # JSON string → struct
df.withColumn("json", F.to_json(F.struct("sku", "qty")))           # struct → JSON string
F.size("items"); F.array_contains("tags", "promo"); F.transform("items", lambda x: x.qty * 2)
```

## Deduplicate, union, sort

```python
df.dropDuplicates(["order_id"])                     # keeps an arbitrary row per key → use a window for "latest"
df1.unionByName(df2, allowMissingColumns=True)      # match by column name, not position
df.orderBy(F.col("amount").desc_nulls_last(), "order_id")
df.distinct().count()
```

## Performance helpers

| Call | Use |
|---|---|
| `df.repartition(200, "customer_id")` | More partitions, or co-locate by key (full shuffle) |
| `df.coalesce(10)` | Fewer partitions before writing (no shuffle) |
| `df.cache()` / `df.persist()` / `df.unpersist()` | Reuse a DataFrame in several actions (not supported on serverless) |
| `F.broadcast(df)` | Small side of a join |
| `df.explain("formatted")` | Physical plan: look for `BroadcastHashJoin`, `SortMergeJoin`, `Exchange` |
| `spark.conf.set("spark.sql.shuffle.partitions", "auto")` | Databricks; with AQE on, partitions are coalesced automatically |

Avoid: Python UDFs when a built-in function exists, `collect()` on big data, `count()` just to check emptiness (use `df.isEmpty()`), and `inferSchema` in production.

## SQL from PySpark

```python
orders.createOrReplaceTempView("orders_v")
spark.sql("SELECT status, COUNT(*) AS n FROM orders_v GROUP BY status").show()

spark.sql("SELECT * FROM main.silver.orders WHERE order_date >= :d", args={"d": "2026-03-01"})  # Spark 3.4+
```

## Actions vs transformations

- **Transformations** (lazy): `select`, `filter`, `withColumn`, `join`, `groupBy().agg()`, `orderBy`.
- **Actions** (run the job): `show`, `count`, `collect`, `take`, `write`, `toPandas`, `foreach`.

**Practice:** [PySpark coding problems](../03-code/pyspark/coding-problems.md) · [PySpark questions](../04-question-bank/python-pyspark/pyspark-interview-qa.md)

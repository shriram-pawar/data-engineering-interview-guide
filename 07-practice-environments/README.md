# 07 · Practice Environments

> **Last checked: November 2026.** Free plans change often. If a step or limit below no longer matches what you see, trust the official docs linked in each guide, and open a PR to fix this page.

Free places to run the code in this repo. Pick a skill, click the link and start practicing. Every option has a free tier, and none of the steps in these guides asks for a credit card.

## Quick start

| Skill | Free tool | Link | Account needed? | Free-tier limits (short version) | Guide |
|---|---|---|---|---|---|
| SQL | DuckDB in the browser | [shell.duckdb.org](https://shell.duckdb.org/) | No | Runs in your browser tab: single thread, limited memory, nothing is saved when you close it | [sql-duckdb.md](sql-duckdb.md) |
| SQL | DuckDB on your computer | [duckdb.org install](https://duckdb.org/docs/installation/) | No | None (your own machine) | [sql-duckdb.md](sql-duckdb.md#option-b-duckdb-on-your-computer) |
| SQL (BigQuery dialect) | BigQuery sandbox | [console.cloud.google.com/bigquery](https://console.cloud.google.com/bigquery) | Google account (no credit card) | 10 GiB storage, 1 TiB of queries a month, tables expire after 60 days, **no DML** (`INSERT`/`UPDATE`/`DELETE`/`MERGE`) | [bigquery-sandbox.md](bigquery-sandbox.md) |
| Python | Google Colab | [colab.research.google.com](https://colab.research.google.com/) | Google account | Sessions run for at most 12 hours, idle sessions time out, resources not guaranteed | [python-colab.md](python-colab.md) |
| PySpark (quick) | Google Colab | [colab.research.google.com](https://colab.research.google.com/) | Google account | Same as Colab; Spark runs on one small machine (local mode) | [pyspark.md](pyspark.md#option-a-google-colab-quick) |
| PySpark (workspace) | Databricks Free Edition | [databricks.com/learn/free-edition](https://www.databricks.com/learn/free-edition) | Databricks account (free) | Serverless only, daily compute quota, Python and SQL only (no R/Scala), personal use only | [pyspark.md](pyspark.md#option-b-databricks-free-edition-workspace) |
| Airflow | Airflow in Docker on your computer | [Airflow Docker quick start](https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose/index.html) | No (Docker Desktop is free for personal use) | Needs at least 4 GB of memory for Docker (8 GB is better); learning only, not production | [airflow-local.md](airflow-local.md) |

**Open the practice notebooks directly:**

| Notebook | Open |
|---|---|
| Python problems ([`python-practice.ipynb`](notebooks/python-practice.ipynb)) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/shriram-pawar/data-engineering-interview-guide/blob/main/07-practice-environments/notebooks/python-practice.ipynb) |
| PySpark problems ([`pyspark-practice.ipynb`](notebooks/pyspark-practice.ipynb)) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/shriram-pawar/data-engineering-interview-guide/blob/main/07-practice-environments/notebooks/pyspark-practice.ipynb) |

Each notebook has the problem text, an empty solution cell and a **check** cell that tells you if your answer is right. They are built from [`03-code/python/`](../03-code/python/) and [`03-code/pyspark/`](../03-code/pyspark/) by [`scripts/build_practice_notebooks.py`](../scripts/build_practice_notebooks.py).

## Which tool should I use?

- **Practicing SQL for most interviews:** start with **DuckDB in the browser**. Nothing to install and no account, and it runs the [FreshCart practice set](../03-code/sql/) as is. Install DuckDB locally once you want your work saved between sessions.
- **Interviewing for a GCP or BigQuery role:** also use the **BigQuery sandbox**. BigQuery syntax differs in places (`QUALIFY`, `UNNEST`, date functions, `PIVOT`), and interviewers notice. The sandbox also lets you query Google's large public datasets.
- **Python coding rounds:** **Colab**. Open the Python notebook with the badge above and you're coding in under a minute.
- **PySpark coding rounds:** **Colab** for quick drills on small DataFrames. Use **Databricks Free Edition** when you're targeting Databricks roles and want to practice in a real workspace (notebooks, Unity Catalog, SQL warehouse, jobs).
- **Airflow or Cloud Composer (now Managed Service for Apache Airflow) questions:** run **Airflow locally in Docker**. It's the only option here that needs a reasonably powerful laptop (Docker needs at least 4 GB of memory).
- **Low on time:** DuckDB in the browser and Colab need no setup beyond a Google account for Colab.

## What each guide covers

Every guide has the same sections:

1. A direct link to sign up or launch the tool
2. **Don't have an account?** Creating a free account (free tier only, no credit card)
3. First-time setup after you log in
4. A small "hello world" check that it works
5. How to run this repo's own code there
6. Free-tier limits and common errors

Each guide also says which steps were tested and which were checked against official docs only.

---

No affiliate links. All tools are free tiers from their official providers.

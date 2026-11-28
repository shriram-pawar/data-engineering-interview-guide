# PySpark practice: Google Colab or Databricks Free Edition

> **Last checked: November 2026.** Databricks **Community Edition** has been replaced by **Databricks Free Edition**. Older tutorials that mention Community Edition are out of date.

Two free ways to practice PySpark, with no local Spark install:

| | Option A: Google Colab | Option B: Databricks Free Edition |
|---|---|---|
| Best for | Quick drills on small DataFrames | Practicing in a real Databricks workspace |
| Account | Google account | Free Databricks account |
| Spark | Installed with `pip`; local mode on one machine | Preconfigured; serverless compute |
| Setup time | About 1 minute | About 5 minutes |
| Tested for this guide | **Not tested** | **Not tested** |

**Practice notebook (works in both):** [`notebooks/pyspark-practice.ipynb`](notebooks/pyspark-practice.ipynb)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/shriram-pawar/data-engineering-interview-guide/blob/main/07-practice-environments/notebooks/pyspark-practice.ipynb)

It has all 10 problems from [`03-code/pyspark/coding-problems.md`](../03-code/pyspark/coding-problems.md), each with a data cell, an empty solution cell and a check cell. Answers are in [`coding-solutions.md`](../03-code/pyspark/coding-solutions.md).

---

## Option A: Google Colab (quick)

**Launch:** [colab.research.google.com](https://colab.research.google.com/)

### Don't have an account?

You need a free Google account, with no credit card. See [python-colab.md → Don't have an account?](python-colab.md#dont-have-an-account)

### First-time setup

1. Click the **Open in Colab** badge above, then **File → Save a copy in Drive**.
2. Click **Connect** (the default CPU runtime is enough).
3. Run the first cell (**setup**). If PySpark is missing it installs it, then it starts a local Spark session. The first run takes about a minute.

Starting from a blank notebook instead? Put this in the first cell:

```python
!pip install -q pyspark
from pyspark.sql import SparkSession
spark = SparkSession.builder.master("local[2]").appName("practice").getOrCreate()
```

### Hello world

```python
spark.range(3).show()
print("Spark", spark.version)
```

You should see a small table with ids `0`, `1` and `2`, then the Spark version.

### Run this repo's PySpark problems

- Work through the practice notebook: run each **data** cell, write your **solution**, then run the **check** cell (`✅ PS1 passed`).
- Or copy any code block from [`coding-problems.md`](../03-code/pyspark/coding-problems.md) and [`coding-solutions.md`](../03-code/pyspark/coding-solutions.md) into a cell. Run the setup cell first so `spark`, `F` and `Window` exist.

### Limits and common errors (Colab)

Colab's free-tier limits apply: at most 12 hours per session, idle timeouts, and resources that aren't guaranteed (see [python-colab.md](python-colab.md#free-tier-limits)). Spark runs in **local mode on one machine**, which is fine for learning the API but tells you nothing about cluster performance.

| Error | Cause and fix |
|---|---|
| `Java gateway process exited before sending its port number` / `JAVA_HOME is not set` | Spark needs Java (PySpark 4 needs Java 17 or later). Run `!java -version`. If it's missing or too old, run `!apt-get install -y -qq openjdk-17-jdk-headless`, then **Runtime → Restart session** and run the setup cell again. |
| `NameError: name 'spark' is not defined` | Run the setup cell first (also after every runtime restart). |
| `AttributeError: 'NoneType' object has no attribute ...` in a check cell | The solution cell still has the `None` placeholder. Write your solution there. |
| Very slow first run | Installing PySpark takes a while. Later runs in the same session are fast. |

---

## Option B: Databricks Free Edition (workspace)

**Launch:** [databricks.com/learn/free-edition](https://www.databricks.com/learn/free-edition) · [Sign up](https://login.databricks.com/?intent=CE_SIGN_UP)

Free Edition is a free, serverless-only Databricks workspace for students, hobbyists and people learning data and AI. It's for personal use, not production or commercial work.

### Don't have an account?

1. Open the [Free Edition sign-up page](https://login.databricks.com/?intent=CE_SIGN_UP).
2. Choose a sign-up method (for example Google, Microsoft or email). Make sure you pick **Free Edition**, not the paid-platform free trial.
3. Databricks creates a workspace for you. You don't need your own AWS, Azure or GCP account.

Official steps: [Sign up for Databricks Free Edition](https://docs.databricks.com/aws/en/getting-started/free-edition).

### First-time setup

1. Log in. Your workspace already has serverless compute and default storage, so there's no cluster to create.
2. Click **New → Notebook**. The notebook connects to serverless compute on its own (or pick **Serverless** from the compute menu at the top).
3. In notebooks, `spark` is already defined, so you don't need `SparkSession.builder`.

### Hello world

```python
spark.range(3).show()
print("Spark", spark.version)
```

Or in a SQL cell: `SELECT 'hello, databricks' AS greeting`.

### Run this repo's PySpark problems

**Import the practice notebook:**

1. In the sidebar, click **Workspace**, open your home folder, then click the **⋮** menu (or right-click) and choose **Import**.
2. Choose **URL** and paste:
   `https://raw.githubusercontent.com/shriram-pawar/data-engineering-interview-guide/main/07-practice-environments/notebooks/pyspark-practice.ipynb`
   (Or download [`pyspark-practice.ipynb`](notebooks/pyspark-practice.ipynb) and choose **File**.)
3. Open the notebook and run the setup cell. It spots the existing `spark` session and skips the install.

**Or clone the whole repo** with a Git folder: **Workspace → Create → Git folder**, then paste `https://github.com/shriram-pawar/data-engineering-interview-guide`. A public repo needs no Git credentials to clone. See [Git folders](https://docs.databricks.com/aws/en/repos/).

Databricks practice ideas from this repo: [`04-question-bank/databricks/`](../04-question-bank/databricks/) and [`02-cloud-platforms/azure-databricks/`](../02-cloud-platforms/azure-databricks/). You can also run the FreshCart SQL ([`practice-schema.sql`](../03-code/sql/practice-schema.sql)) in the Databricks SQL editor. Most of it is standard SQL, but DuckDB-specific bits (see the notes in the solutions file) need small changes.

### Free-tier limits (Databricks)

From the official [Free Edition limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations) page:

- **Serverless compute only.** Custom compute configurations aren't supported, and compute size and usage are limited.
- **Daily quota.** If you exceed it, compute shuts down for the rest of the day (in extreme cases, the rest of the month).
- **One SQL warehouse,** limited to 2X-Small. Up to 5 concurrent job tasks, one active pipeline per pipeline type.
- **Python and SQL only.** R and Scala aren't supported, and neither are legacy Databricks features.
- **Outbound internet is limited** to a set of trusted domains, so `pip install` or downloads from some sites can fail.
- One workspace and one metastore per account; no account console.
- **No commercial use.** Inactive accounts may be deleted after a long period.

### Common errors (Databricks)

| Error | Cause and fix |
|---|---|
| Compute unavailable or shut down for the day | You hit the daily quota. Wait until the next day, and keep practice data small. |
| `sparkContext` / RDD / `spark.conf.set(...)` errors | Serverless compute uses Spark Connect, which doesn't support RDD APIs and many Spark configs. Use the DataFrame API (everything in this repo does). |
| Cluster creation options are missing | Expected: Free Edition is serverless-only. Attach the notebook to **Serverless**. |
| Import from URL fails | Download the `.ipynb` file and import it as **File** instead. |
| `%scala` or `%r` cells fail | R and Scala aren't supported on Free Edition. |
| Old guides tell you to sign up for Community Edition | Community Edition was retired. Use Free Edition. |

---

**Tested for this guide (November 2026):** every code cell in the PySpark notebook was checked for valid Python syntax. **Not tested:** running the notebook (no Java runtime was available on the test machine), Colab, and Databricks Free Edition (sign-up, import, Git folders). Those steps follow the official Databricks and Colab docs. The check cells are written against the expected outputs in `coding-problems.md`. If one fails with a correct answer, please open an issue.

# SQL practice with DuckDB

> **Last checked: November 2026** (DuckDB 2.0.1 LTS).

DuckDB is a free, open-source SQL database that runs in your browser or on your computer, with no server and no account. The [FreshCart practice set](../03-code/sql/) was written and verified on DuckDB, so every query runs as is.

**Launch:** [shell.duckdb.org](https://shell.duckdb.org/) (browser) · [duckdb.org/docs/installation](https://duckdb.org/docs/installation/) (install)

| | Browser shell | Local install |
|---|---|---|
| Setup | None | 1 command |
| Account | Not needed | Not needed |
| Saves your tables | No (lost when you close the tab) | Yes, in a `.duckdb` file |
| Tested for this guide | **Not tested** (steps from official docs) | **Tested** (DuckDB 2.0.1 CLI on macOS) |

---

## Option A: DuckDB in the browser

### Don't have an account?

You don't need one. DuckDB runs fully inside your browser tab (WebAssembly), and nothing is sent to a server.

### First-time setup

1. Open [shell.duckdb.org](https://shell.duckdb.org/) in Chrome, Edge, Firefox or Safari.
2. Wait for the `duckdb>` prompt. That's all.

### Hello world

Type this and press Enter:

```sql
SELECT 'hello, duckdb' AS greeting, version() AS version;
```

You should get one row with your greeting and the DuckDB version.

### Run this repo's SQL

1. Open [`03-code/sql/practice-schema.sql`](../03-code/sql/practice-schema.sql) on GitHub, click **Raw**, then select all and copy.
2. Paste it into the shell and press Enter. It creates 10 FreshCart tables with sample rows.
3. Check that it worked:

   ```sql
   SELECT region, COUNT(*) AS customers FROM customers GROUP BY region ORDER BY region;
   ```

   Expected: `East`, `North`, `South` and `West`, each with `2`.
4. Read a problem in [`04-question-bank/sql/sql-coding-questions.md`](../04-question-bank/sql/sql-coding-questions.md), write your query in the shell, then compare it with [`03-code/sql/practice-solutions.sql`](../03-code/sql/practice-solutions.sql).

> Tables live only in the open tab. If you reload or close it, paste the schema again.

---

## Option B: DuckDB on your computer

### Don't have an account?

You don't need one. DuckDB is a single free program.

### First-time setup

Install the command-line shell (commands from the [official install page](https://duckdb.org/docs/installation/)):

| OS | Command |
|---|---|
| macOS / Linux | `curl https://install.duckdb.org \| bash` |
| Windows (PowerShell) | `powershell -NoExit -ExecutionPolicy Bypass -Command "irm https://install.duckdb.org/install.ps1 \| iex"` |
| Any OS with Python | `pip install duckdb-cli` (command-line shell) or `pip install duckdb` (Python library) |

Open a new terminal afterwards so the `duckdb` command is found.

### Hello world

```bash
duckdb :memory: "SELECT 'hello, duckdb' AS greeting, version() AS version"
```

### Run this repo's SQL

From the repo root:

```bash
cd 03-code/sql
duckdb freshcart.duckdb < practice-schema.sql      # create the 10 tables (re-run any time to reset)
duckdb freshcart.duckdb < practice-solutions.sql   # run every solution
duckdb freshcart.duckdb                            # open an interactive prompt to practice
```

Inside the interactive prompt you can also load a file with `.read practice-schema.sql`, and leave with `.quit`.

Files used:

- Schema and data: [`03-code/sql/practice-schema.sql`](../03-code/sql/practice-schema.sql)
- Solutions: [`03-code/sql/practice-solutions.sql`](../03-code/sql/practice-solutions.sql)
- Problem statements: [`04-question-bank/sql/sql-coding-questions.md`](../04-question-bank/sql/sql-coding-questions.md)

Prefer Python? The same works in a script or a [Colab](python-colab.md) notebook:

```python
import duckdb                      # pip install duckdb

con = duckdb.connect("freshcart.duckdb")
con.execute(open("practice-schema.sql").read())
con.sql("SELECT region, COUNT(*) AS customers FROM customers GROUP BY region ORDER BY region").show()
```

> `freshcart.duckdb` is a local practice file. Don't commit it.

---

## Free-tier limits

DuckDB is free and open source, with no quotas. The only limits come from where it runs:

- **Browser shell:** uses a single thread by default, and memory is capped by WebAssembly (4 GB at most, often less in practice). Tables are lost when the tab closes. Reading files from other websites only works if that site allows cross-origin (CORS) requests. Details: [DuckDB-Wasm overview](https://duckdb.org/docs/stable/clients/wasm/overview).
- **Local install:** limited only by your computer.

## Common errors

| Error | Cause and fix |
|---|---|
| `Catalog Error: Table with name customers does not exist` | The schema hasn't been loaded in this session (or you reloaded the browser tab). Run `practice-schema.sql` first. |
| `duckdb: command not found` | Open a new terminal after installing, or use the full path the installer printed. |
| `Parser Error` on a solution that works elsewhere | Some syntax is DuckDB-specific (`INTERVAL n DAY`, `STRFTIME`, `generate_series` over dates). The notes next to each solution give the PostgreSQL and BigQuery versions. |
| A pasted script stops halfway in the browser | Check the paste included the full file (use the **Raw** view on GitHub), then paste again. The script drops and recreates each table, so re-running is safe. |
| Results differ from the solution file | Run `practice-schema.sql` again to reset the data. Earlier experiments may have changed rows. |

---

**Tested for this guide (November 2026):** DuckDB 2.0.1 CLI and Python library on macOS: the hello world, loading `practice-schema.sql`, the `.read` command, the region check, and all 26 statements in `practice-solutions.sql` (no errors). **Not tested:** the browser shell at shell.duckdb.org (steps follow the official docs).

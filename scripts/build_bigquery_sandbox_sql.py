"""Convert 03-code/sql/practice-schema-bigquery.sql (CREATE + INSERT) into
practice-schema-bigquery-sandbox.sql, a DDL-only script for the BigQuery sandbox,
which does not allow DML.

Usage: python scripts/build_bigquery_sandbox_sql.py
"""
import re
from pathlib import Path

SQL_DIR = Path(__file__).resolve().parent.parent / "03-code" / "sql"
src = (SQL_DIR / "practice-schema-bigquery.sql").read_text()

HEADER = """-- ============================================================
-- FreshCart SQL Practice Set: schema and sample data (BigQuery SANDBOX)
-- FreshCart is a fictional online grocery delivery company.
-- All names, emails (reserved .test domain) and numbers are made up.
--
-- Same tables and rows as practice-schema-bigquery.sql, written without
-- INSERT statements. The BigQuery sandbox (no billing account) blocks DML
-- (INSERT/UPDATE/DELETE/MERGE), so each table is created with
-- CREATE TABLE ... AS SELECT from an array of typed STRUCTs instead.
-- Works with or without billing. Sandbox tables expire after 60 days:
-- just run this script again to recreate them.
--
-- Creates a dataset named `freshcart` in your default project.
-- Run the whole script in the BigQuery console (multi-statement query).
-- Setup guide: 07-practice-environments/bigquery-sandbox.md
-- Solutions:   practice-solutions-bigquery.sql
-- Generated from practice-schema-bigquery.sql by
-- scripts/build_bigquery_sandbox_sql.py: edit that file, then re-run the script.
-- ============================================================
"""

body = src.split("CREATE SCHEMA IF NOT EXISTS freshcart;", 1)[1]
pattern = re.compile(
    r"(?P<pre>(?:--[^\n]*\n)*)"                     # comment lines above the table
    r"CREATE OR REPLACE TABLE (?P<t>freshcart\.\w+) \(\n(?P<cols>.*?)\n\);\n"
    r"INSERT INTO (?P=t) VALUES\n(?P<rows>.*?);(?P<tail>[^\n]*)\n",
    re.S,
)
out, n = [HEADER, "\nCREATE SCHEMA IF NOT EXISTS freshcart;\n"], 0
for m in pattern.finditer(body):
    n += 1
    rows = m.group("rows").rstrip()
    tail = m.group("tail").strip()
    if tail:                                        # keep trailing comments, on their own line
        rows += "\n  " + tail
    out.append(
        f"\n{m.group('pre')}CREATE OR REPLACE TABLE {m.group('t')} AS\n"
        f"SELECT * FROM UNNEST(ARRAY<STRUCT<\n{m.group('cols')}\n>>[\n{rows}\n]);\n"
    )
(SQL_DIR / "practice-schema-bigquery-sandbox.sql").write_text("".join(out))
print(f"converted {n} tables")

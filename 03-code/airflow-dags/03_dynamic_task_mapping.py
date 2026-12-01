"""
03 - Dynamic task mapping (Airflow 3)

What it shows:
  - expand(): one task instance per table, decided at run time (not when the file is parsed)
  - partial(): arguments shared by every mapped instance
  - map_index_template: readable names ("orders", "customers") instead of 0, 1, 2 in the UI
  - max_active_tis_per_dag: a cap on how many mapped copies run at once, to protect the source
  - A reduce step that collects all mapped results

Data: fictional FreshCart table names and row counts. No cloud account needed.

Run it:
  - Locally without a scheduler:  python 03_dynamic_task_mapping.py
  - In the Docker setup from 07-practice-environments/airflow-local.md: copy this file into dags/
"""

from __future__ import annotations

from datetime import datetime, timezone

from airflow.sdk import dag, get_current_context, task

FAKE_ROW_COUNTS = {"customers": 10, "products": 8, "orders": 25, "order_items": 40, "deliveries": 18}


@dag(
    dag_id="freshcart_dynamic_task_mapping",
    schedule="@daily",
    start_date=datetime(2026, 11, 1),
    catchup=False,
    tags=["freshcart", "example"],
)
def freshcart_dynamic_task_mapping():
    @task
    def list_tables() -> list[str]:
        """In real life: read a control table or list a bucket prefix."""
        return sorted(FAKE_ROW_COUNTS)

    @task(map_index_template="{{ table_name }}", max_active_tis_per_dag=2)
    def copy_table(table: str, target_dataset: str) -> dict:
        context = get_current_context()
        context["table_name"] = table             # used by map_index_template
        rows = FAKE_ROW_COUNTS[table]
        print(f"Copying {table} into {target_dataset}.{table} for {context['ds']}: {rows} rows")
        return {"table": table, "rows": rows}

    @task
    def summarize(results: list[dict]) -> int:
        total = sum(r["rows"] for r in results)
        print(f"Copied {len(results)} tables, {total} rows in total")
        return total

    copied = copy_table.partial(target_dataset="staging").expand(table=list_tables())
    summarize(copied)


dag_object = freshcart_dynamic_task_mapping()

if __name__ == "__main__":
    dag_object.test(logical_date=datetime(2026, 11, 20, tzinfo=timezone.utc))

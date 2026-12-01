# Lakeflow Jobs and Declarative Automation Bundles — Use Cases, Implementation & Code

> **Last checked: November 2026** against the [Azure Databricks docs](https://learn.microsoft.com/en-us/azure/databricks/jobs/). Names: **Lakeflow Jobs** was *Databricks Workflows / Jobs*. **Declarative Automation Bundles** were *Databricks Asset Bundles (DABs)* until March 2026. The `databricks bundle` CLI commands and `databricks.yml` files didn't change.

## What it is
- **Lakeflow Jobs** is Databricks' built-in orchestrator. A job is a graph of **tasks** (notebooks, Python scripts and wheels, SQL, dbt, pipelines, other jobs) with dependencies, conditions, loops, parameters, retries, notifications and triggers.
- **Declarative Automation Bundles** describe jobs, pipelines and other resources as YAML files in Git, and deploy them to dev, test and prod with the Databricks CLI. They're the standard way to do CI/CD for Databricks.

---

## Use Case 1: A daily job with dependent tasks, run on serverless

**Scenario**: Every morning, ingest files, run the orders pipeline, then run a data quality check, and email the team if anything fails.

`resources/daily_orders.job.yml`:
```yaml
resources:
  jobs:
    daily_orders:
      name: daily_orders
      schedule:
        quartz_cron_expression: "0 30 5 * * ?"     # 05:30 every day
        timezone_id: Europe/Amsterdam
      email_notifications:
        on_failure: [data-team@example.com]
      parameters:
        - name: run_date
          default: "{{job.start_time.iso_date}}"
      tasks:
        - task_key: ingest_files
          notebook_task:
            notebook_path: ../src/ingest_orders.py
          max_retries: 2
          min_retry_interval_millis: 300000

        - task_key: run_pipeline
          depends_on: [{ task_key: ingest_files }]
          pipeline_task:
            pipeline_id: ${resources.pipelines.orders_pipeline.id}

        - task_key: quality_check
          depends_on: [{ task_key: run_pipeline }]
          notebook_task:
            notebook_path: ../src/check_orders.py
```

The pipeline it references is defined in the same bundle, in `resources/orders_pipeline.pipeline.yml`:
```yaml
resources:
  pipelines:
    orders_pipeline:
      name: orders_pipeline
      catalog: prod
      schema: sales
      serverless: true
      libraries:
        - file:
            path: ../src/orders_pipeline.sql
```

With no cluster defined, notebook tasks run on **serverless** compute (if serverless is enabled in the workspace). In the notebook, read the job parameter with `dbutils.widgets.get("run_date")`.

**Repair runs:** if `quality_check` fails, fix the problem and click **Repair run**. Only the failed task and the tasks after it run again.

---

## Use Case 2: Start the job when files arrive or tables change, not on a timer

**Scenario**: A partner delivers files at unpredictable times. A second job should run only after the upstream silver tables have changed.

```yaml
# Job A: run when new files land in the volume
trigger:
  pause_status: UNPAUSED
  file_arrival:
    url: /Volumes/prod/bronze/partner_drops/
    min_time_between_triggers_seconds: 600
```

```yaml
# Job B: run when both silver tables have been updated
trigger:
  pause_status: UNPAUSED
  table_update:
    table_names:
      - prod.silver.orders
      - prod.silver.customers
    condition: ALL_UPDATED
    wait_after_last_change_seconds: 300
```

Notes from the docs: one table update trigger can watch up to 25 tables. Watching more than 10 needs **file events** enabled on those tables. The job's run-as identity needs `SELECT` on every watched table.

---

## Use Case 3: Load many tables from one list with a For each task

**Scenario**: Twenty reference tables need the same load notebook, three at a time.

```yaml
tasks:
  - task_key: load_reference_tables
    for_each_task:
      inputs: '["stores", "products", "categories", "suppliers"]'
      concurrency: 3
      task:
        task_key: load_one_table
        notebook_task:
          notebook_path: ../src/load_reference_table.py
          base_parameters:
            table_name: "{{input}}"
```

The list can also come from an earlier task: the first task sets a task value (`dbutils.jobs.taskValues.set("tables", [...])`), and `inputs` references `{{tasks.<task_key>.values.tables}}`. Combine this with an **If/else condition** task to skip work, for example when no new files arrived.

---

## Use Case 4: Deploy the same job to dev and prod with a bundle

**Scenario**: Engineers develop in dev under their own names. Merges to `main` deploy to prod, running as a service principal.

`databricks.yml`:
```yaml
bundle:
  name: orders_platform

include:
  - resources/*.yml

targets:
  dev:
    mode: development          # prefixes resources with the user's name and pauses schedules
    default: true
    workspace:
      host: https://adb-<workspace-id>.<n>.azuredatabricks.net

  prod:
    mode: production
    workspace:
      host: https://adb-<prod-workspace-id>.<n>.azuredatabricks.net
    run_as:
      service_principal_name: <prod-service-principal-application-id>
```

Developer workflow:
```bash
databricks bundle validate              # check the YAML
databricks bundle deploy                # deploy to dev (the default target)
databricks bundle run daily_orders      # run the job in dev
```

CI/CD with GitHub Actions (`.github/workflows/deploy.yml`):
```yaml
name: deploy-prod
on:
  push:
    branches: [main]
jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: prod                       # requires approval in GitHub settings
    env:
      DATABRICKS_HOST: ${{ secrets.DATABRICKS_HOST }}
      DATABRICKS_CLIENT_ID: ${{ secrets.DATABRICKS_CLIENT_ID }}
      DATABRICKS_CLIENT_SECRET: ${{ secrets.DATABRICKS_CLIENT_SECRET }}
    steps:
      - uses: actions/checkout@v4
      - uses: databricks/setup-cli@main
      - run: pip install pytest && pytest tests/        # unit tests first
      - run: databricks bundle validate -t prod
      - run: databricks bundle deploy -t prod
```

Prefer **OIDC workload identity federation** over a client secret where your setup supports it, so there's no long-lived secret in GitHub.

---

## Use Case 5: Watch job health and cost with system tables

**Scenario**: Find the jobs that fail most often and the ones that cost the most.

```sql
-- Failure rate per job over the last 30 days
SELECT j.name,
       COUNT(*)                                          AS runs,
       SUM(CASE WHEN t.result_state = 'FAILED' THEN 1 ELSE 0 END) AS failed_runs
FROM system.lakeflow.job_run_timeline t
JOIN system.lakeflow.jobs j
  ON t.workspace_id = j.workspace_id AND t.job_id = j.job_id
WHERE t.period_start_time >= current_date() - INTERVAL 30 DAYS
  AND t.result_state IS NOT NULL
GROUP BY j.name
ORDER BY failed_runs DESC;
```

For cost per job, group `system.billing.usage` by `usage_metadata.job_id` (see [Databricks Q30](../../04-question-bank/databricks/databricks-interview-qa.md)). Note that `system.lakeflow.jobs` keeps one row per job **change**, so in production queries keep only the latest row per job.

---

## Best practices
- Production jobs run on **serverless** or **job compute**, never on all-purpose clusters, and as a **service principal**, never a person.
- Define everything in a **bundle** in Git. Don't edit production jobs in the UI.
- Make every task **idempotent** so retries and repair runs are safe (`MERGE`, `replaceWhere`, checkpoints).
- Use **file arrival** or **table update** triggers instead of polling schedules when work arrives irregularly.
- Alert on failures and on runs that take much longer than usual (duration threshold notifications).
- Use Lakeflow Jobs when the work is mostly in Databricks. Use ADF or Airflow when orchestrating many external systems.

**Related questions:** [Databricks Q6 (Lakeflow Jobs)](../../04-question-bank/databricks/databricks-interview-qa.md) · [CI/CD for Databricks in real interviews](../../04-question-bank/real-world-asked/devops.md)

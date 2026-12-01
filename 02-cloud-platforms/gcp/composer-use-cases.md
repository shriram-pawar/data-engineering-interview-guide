# Managed Service for Apache Airflow (Cloud Composer) — Use Cases, Implementation & Code

> **Last checked: December 2026** against the Managed Service for Apache Airflow documentation and Apache Airflow 3.4. Placeholders (`my-project`, `my-env`, `us-central1`) must be replaced.

## What it is
Google Cloud's managed **Apache Airflow**. Google renamed **Cloud Composer** to **Managed Service for Apache Airflow** in 2026; the generations are now called **Gen 1, 2 and 3** (Composer 1, 2 and 3), and the `gcloud composer` commands, APIs and IAM roles keep the old name. You write DAGs in Python and put them in the environment's Cloud Storage bucket; Google runs the scheduler, DAG processor, workers, triggerer, web server and metadata database.

**Gen 3** environments support both Airflow 2 and Airflow 3, run on Google-managed infrastructure (no GKE cluster in your project), and bill in DCU-hours. An Airflow 2 environment can't be upgraded to Airflow 3 in place: you create a new environment and migrate.

Interview questions: [Airflow and Composer question bank](../../04-question-bank/gcp/airflow-composer-interview-qa.md) · Example DAGs: [`03-code/airflow-dags/`](../../03-code/airflow-dags/) · Concepts: [Airflow cheat sheet](../../06-cheat-sheets/airflow-concepts.md)

---

## Use Case 1: Create a Gen 3 environment with Airflow 3

**Scenario**: A data team needs a new orchestration environment for BigQuery, Dataflow and Dataproc pipelines.

**Implementation steps**:
1. Create a **dedicated service account** for the environment and grant it `roles/composer.worker` plus only the roles its DAGs need (for example `roles/bigquery.jobUser` on the project and `roles/bigquery.dataEditor` on specific datasets).
2. Pick an image version from the [version list](https://cloud.google.com/composer/docs/composer-versions). Versions look like `composer-3-airflow-<airflow version>-build.<n>`.
3. Create the environment.

```bash
gcloud iam service-accounts create airflow-runner --display-name="Airflow environment"

gcloud projects add-iam-policy-binding my-project \
  --member="serviceAccount:airflow-runner@my-project.iam.gserviceaccount.com" \
  --role="roles/composer.worker"

gcloud composer environments create my-env \
  --location=us-central1 \
  --image-version=composer-3-airflow-AIRFLOW_VERSION-build.BUILD \
  --environment-size=small \
  --service-account=airflow-runner@my-project.iam.gserviceaccount.com
```

**Result**: After the environment is created, `gcloud composer environments describe my-env --location=us-central1` shows the Airflow UI URL (`config.airflowUri`) and the DAGs folder (`config.dagGcsPrefix`).

---

## Use Case 2: Deploy DAGs with CI/CD instead of manual uploads

**Scenario**: Engineers were dragging DAG files into the bucket by hand. A broken import took down a dozen DAGs before anyone noticed.

**Pattern**: test every DAG in CI, then sync the folder to the bucket from the main branch only.

```python
# tests/test_dag_integrity.py  (run with pytest in CI, in an image with the same Airflow version)
from airflow.dag_processing.dagbag import DagBag


def test_dags_import_cleanly():
    bag = DagBag(dag_folder="dags/")
    assert not bag.import_errors, bag.import_errors


def test_every_dag_has_owner_tags_and_retries():
    for dag_id, dag in DagBag(dag_folder="dags/").dags.items():
        assert dag.tags, f"{dag_id} has no tags"
        assert dag.default_args.get("retries", 0) >= 1, f"{dag_id} has no retries"
```

```bash
# Deploy step (CI authenticates with Workload Identity Federation, no key file)
DAGS_PREFIX=$(gcloud composer environments describe my-env \
  --location=us-central1 --format="value(config.dagGcsPrefix)")

gcloud storage rsync dags/ "$DAGS_PREFIX" --recursive --delete-unmatched-destination-objects
```

**Result**: A DAG with an import error fails the pull request instead of breaking production. Deleting a file from Git removes it from the environment.

---

## Use Case 3: Manage Python packages and Airflow settings

**Scenario**: A DAG needs an extra library, and the team wants connections and variables in Secret Manager instead of the Airflow database.

```bash
# Extra PyPI packages (pin versions; the environment rebuilds, which takes a while)
cat > requirements.txt <<'EOF'
pandas-gbq  # pin the version you tested with, e.g. pandas-gbq==X.Y.Z
EOF
gcloud composer environments update my-env --location=us-central1 \
  --update-pypi-packages-from-file=requirements.txt

# Use Secret Manager as the secrets backend
gcloud composer environments update my-env --location=us-central1 \
  --update-airflow-configs=secrets-backend=airflow.providers.google.cloud.secrets.secret_manager.CloudSecretManagerBackend

# A connection stored as a secret named airflow-connections-<conn_id>
printf 'postgresql://report_user:CHANGE_ME@10.0.0.12:5432/freshcart' | \
  gcloud secrets create airflow-connections-freshcart_db --data-file=-
```

The environment's service account needs `roles/secretmanager.secretAccessor`. Airflow then looks up `airflow-connections-<id>` and `airflow-variables-<key>` in Secret Manager before the metadata database.

**Result**: Secrets stay in Secret Manager (with audit logs and rotation), and DAG code reads them through normal `conn_id`s.

---

## Use Case 4: Trigger a DAG from an event through the Airflow REST API

**Scenario**: A Cloud Run service receives a "file ready" webhook from a partner and must start a DAG run with the file path.

```python
# trigger_dag.py  (pip install google-auth requests)
import google.auth
from google.auth.transport.requests import AuthorizedSession

AIRFLOW_URI = "https://example-dot-us-central1.composer.googleusercontent.com"  # config.airflowUri
DAG_ID = "freshcart_partner_file_load"

credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
session = AuthorizedSession(credentials)

response = session.post(
    f"{AIRFLOW_URI}/api/v2/dags/{DAG_ID}/dagRuns",
    json={
        "logical_date": None,                        # required field in Airflow 3; None = no logical date
        "conf": {"gcs_path": "gs://my-bucket/landing/partner/2026-12-02/orders.csv"},
    },
    timeout=30,
)
response.raise_for_status()
print(response.json()["dag_run_id"])
```

The calling service account needs an Airflow role that allows triggering runs (for example **User** or **Op** in the Airflow UI access settings) and `roles/composer.user`. Airflow 3 uses REST API **v2** (`/api/v2/...`); Airflow 2 environments use `/api/v1/...`.

**Alternatives**: event-driven scheduling with an `AssetWatcher` on a Pub/Sub subscription ([Q30](../../04-question-bank/gcp/airflow-composer-interview-qa.md)), or a deferrable sensor if the DAG already runs on a schedule.

---

## Use Case 5: Develop and test DAGs locally

**Scenario**: Each change to a DAG takes minutes to test in the shared environment.

Options, from lightest to closest to production:
1. **`dag.test()`** in a local virtual environment with the same Airflow version. Runs every task in one process, with no scheduler. All local DAGs in [`03-code/airflow-dags/`](../../03-code/airflow-dags/) work this way.
2. **The official Docker Compose setup**: see [run Airflow locally](../../07-practice-environments/airflow-local.md).
3. **The Composer Local Development CLI** (`composer-dev`), which runs the same image as a given environment version in Docker.

---

## Monitoring
- **Environment health:** the Monitoring tab in the console shows environment health, scheduler heartbeats, DAG processor parse times, worker CPU and memory, and database health. Alert on unhealthy environment and on missing scheduler heartbeats.
- **DAG and task failures:** `on_failure_callback` to chat or paging, plus log-based alerts in Cloud Logging on task failures.
- **Lateness:** Deadline Alerts in Airflow 3 (SLAs in Airflow 2). Also monitor data freshness in the target tables.
- **Parse time:** long DAG parse times delay scheduling for every DAG. Keep top-level code light.

---

## Best practices
- **Airflow orchestrates; it doesn't process data.** Push heavy work to BigQuery, Dataflow, Dataproc or Cloud Run and use deferrable operators to wait for it.
- **Idempotent tasks keyed on the logical date**, so retries and backfills are safe. In Airflow 3, use `CronDataIntervalTimetable` if a daily run must cover the previous day (see [Q28](../../04-question-bank/gcp/airflow-composer-interview-qa.md)).
- **One environment per stage** (dev, test, prod), deployed from Git by CI/CD.
- **Least-privilege service account** for the environment; per-task impersonation (`impersonation_chain`) for tasks that need different permissions.
- **Pin package versions** and test upgrades in a non-production environment first.
- **Size from metrics:** add workers when tasks queue, add schedulers or DAG processors when parsing or scheduling lags.

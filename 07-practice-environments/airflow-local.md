# Airflow practice: run Airflow locally with Docker

> **Last checked: November 2026** (Apache Airflow 3.4.0).

The official Airflow project ships a `docker-compose.yaml` that starts a complete Airflow on your computer: API server and web UI, scheduler, DAG processor, worker, triggerer, PostgreSQL and Redis. It's the quickest way to test DAGs and practice for Airflow and Cloud Composer (now Managed Service for Apache Airflow) interview questions.

**Launch:** [Running Airflow in Docker (official quick start)](https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose/index.html) · [Docker Desktop download](https://www.docker.com/products/docker-desktop/)

> The official docs say this setup is for **learning and exploration only**. It has no production-grade security.

---

## Don't have an account?

Airflow needs no account. You need **Docker**:

- **macOS / Windows:** install [Docker Desktop](https://www.docker.com/products/docker-desktop/). It's free for personal use, education, open-source projects and small businesses (fewer than 250 employees **and** less than $10 million annual revenue), per the [Docker Desktop license](https://docs.docker.com/subscription-billing/desktop-license/). Installing it doesn't require a Docker account.
- **Linux:** install Docker Engine and the Compose plugin ([Get Docker](https://docs.docker.com/get-docker/)).

You need **Docker Compose v2.14.0 or newer** (`docker compose version`). The old `docker-compose` v1 isn't supported.

## First-time setup

1. **Give Docker enough memory: at least 4 GB, ideally 8 GB.** In Docker Desktop: **Settings → Resources → Memory**. With too little, the Airflow web server keeps restarting.
2. Make a working folder **outside** this repo (Airflow writes logs and config there), and download the official compose file:

   ```bash
   mkdir airflow-practice && cd airflow-practice
   curl -LfO 'https://airflow.apache.org/docs/apache-airflow/3.4.0/docker-compose.yaml'
   mkdir -p ./dags ./logs ./plugins ./config
   ```

   For a newer Airflow version, get the matching `curl` line from the [quick start page](https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose/index.html).
3. Set the user ID:
   - **Linux:** `echo -e "AIRFLOW_UID=$(id -u)" > .env`. This step is required, or files in `dags/` and `logs/` end up owned by root.
   - **macOS / Windows:** optional. To silence the warning, create a `.env` file containing `AIRFLOW_UID=50000`.
4. Initialise the database and create the login user (first time only):

   ```bash
   docker compose up airflow-init
   ```

   Wait until you see `airflow-init-1 exited with code 0`.
5. Start Airflow:

   ```bash
   docker compose up        # or: docker compose up -d  (runs in the background)
   ```

6. Open **http://localhost:8080** and log in with **`airflow` / `airflow`**.

## Hello world

The compose file loads Airflow's **example DAGs** by default, so the DAG list in the UI is already full. Unpause any example (for example a `tutorial` DAG) with the toggle, then click **Trigger**. A green run means everything works.

From the command line:

```bash
docker compose run airflow-worker airflow info          # prints version and config
docker compose run airflow-worker airflow dags list     # lists all DAGs Airflow found
```

Tip: to hide the examples, set `AIRFLOW__CORE__LOAD_EXAMPLES: 'false'` in `docker-compose.yaml`, then run `docker compose down` and `docker compose up` again.

## Test DAGs from this repo

DAGs go in the `dags/` folder you created. Airflow picks up new files on its own, but it can take a few minutes for a new DAG to show up.

> [`03-code/airflow-dags/`](../03-code/airflow-dags/) doesn't have any DAG files yet. Once DAGs are added there, copy them into your `dags/` folder:
>
> ```bash
> cp /path/to/data-engineering-interview-guide/03-code/airflow-dags/*.py ./dags/
> ```

Until then, test your setup with this small DAG. Save it as `dags/practice_hello.py`:

```python
"""A tiny extract -> transform -> load DAG for checking a local Airflow setup."""
from datetime import datetime

from airflow.sdk import dag, task


@dag(schedule=None, start_date=datetime(2026, 1, 1), catchup=False, tags=["practice"])
def practice_hello():
    @task
    def extract():
        return [3, 1, 2]

    @task
    def transform(values):
        return sorted(values)

    @task
    def load(values):
        print(f"Loaded {len(values)} rows: {values}")

    load(transform(extract()))


practice_hello()
```

Then:

```bash
docker compose run airflow-worker airflow dags list-import-errors     # should list no errors
docker compose run airflow-worker airflow dags test practice_hello    # runs one DAG run locally
```

Or find `practice_hello` in the UI, unpause it and click **Trigger**. The `load` task's log should show `Loaded 3 rows: [1, 2, 3]`.

Airflow interview questions to practice with: [`04-question-bank/gcp/airflow-composer-interview-qa.md`](../04-question-bank/gcp/airflow-composer-interview-qa.md).

## Stop and clean up

```bash
docker compose down                                   # stop (keeps the database)
docker compose down --volumes --remove-orphans        # stop and delete the database
```

To remove everything, including the downloaded images, run `docker compose down --volumes --rmi all`, then delete the `airflow-practice` folder.

---

## Free-tier limits

Airflow is free and open source (Apache License 2.0). The limits come from your computer and Docker:

- Docker needs **at least 4 GB of memory (ideally 8 GB)**, and enough disk space for the images (a few GB).
- Docker Desktop needs a paid subscription for larger companies (250+ employees or $10M+ revenue) and government use. Personal learning is free.
- This setup is for learning only. Don't use it in production.

## Common errors

| Error | Cause and fix |
|---|---|
| Web server keeps restarting, or containers show `unhealthy` | Not enough memory. Give Docker at least 4 GB (8 GB is better) and run `docker compose up` again. |
| `Cannot connect to the Docker daemon` | Docker isn't running. Start Docker Desktop (or `sudo systemctl start docker` on Linux). |
| `Bind for 0.0.0.0:8080 failed: port is already allocated` | Something else is using port 8080. Stop it, or change the `"8080:8080"` port mapping in `docker-compose.yaml` to, say, `"8081:8080"`, and open `localhost:8081`. |
| `PermissionError` on `logs/` or `dags/` (Linux) | `AIRFLOW_UID` isn't set. Create `.env` as in step 3, then run `docker compose down` and start again. |
| My DAG doesn't show up in the UI | Wait a few minutes, then run `airflow dags list-import-errors` (see above). It shows syntax or import errors in your file. |
| `ModuleNotFoundError: No module named '...'` in a DAG | The package isn't in the Airflow image. The official docs recommend [building a custom image](https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose/index.html) that adds it. |
| `docker-compose: command not found` or YAML errors | You're on Compose v1. Install Compose v2 and use `docker compose` (with a space). |

---

**Tested for this guide (November 2026):** **not tested.** Docker wasn't running on the test machine. All commands come from the official Airflow 3.4.0 quick start and `docker-compose.yaml` (checked November 2026). The `practice_hello` DAG uses the Airflow 3 `airflow.sdk` imports from the official docs, but it hasn't been run.

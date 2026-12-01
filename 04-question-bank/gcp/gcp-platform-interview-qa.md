# GCP Platform — Interview Question Bank

*(Cross-service GCP questions: choosing storage and processing services, IAM, governance and security. Service-specific questions are in the other files in this folder.)*

> Format: Question · Answer · Follow-ups · Difficulty

---

### Q1: What does each core data service do: Cloud Storage, BigQuery, Dataflow, Dataproc and Pub/Sub?

**Answer:**
| Service | Role | Typical use |
|---|---|---|
| **Cloud Storage** | Object storage | Landing zone, data lake, archives, files of any format |
| **Pub/Sub** | Messaging / event ingestion | Decoupling producers and consumers, streaming input |
| **Dataflow** | Managed Apache Beam (batch and streaming) | Streaming pipelines, large transformations, windowing |
| **Dataproc** | Managed Spark/Hadoop | Existing Spark jobs, ML with Spark, lift-and-shift Hadoop |
| **BigQuery** | Serverless data warehouse | Analytics SQL, reporting, ELT transformations, BigQuery ML |

A common combination: events → **Pub/Sub** → **Dataflow** → **BigQuery**, with raw copies in **Cloud Storage** and batch Spark jobs on **Dataproc**.

```mermaid
flowchart LR
    A[Applications] --> P[Pub/Sub]
    F[Files] --> G[(Cloud Storage)]
    P --> D[Dataflow]
    G --> D
    G --> DP[Dataproc]
    D --> B[(BigQuery)]
    DP --> B
    B --> L[Dashboards]
```

**Follow-ups:**
- When would you load straight into BigQuery and skip Dataflow?
- What would make you pick Dataproc over Dataflow for a new pipeline?

**Difficulty:** Easy

---

### Q2: How do you choose between Cloud SQL, BigQuery and Bigtable?

**Answer:**
| | Cloud SQL | BigQuery | Bigtable |
|---|---|---|---|
| Type | Managed MySQL / PostgreSQL / SQL Server | Serverless columnar warehouse | Wide-column NoSQL |
| Workload | OLTP: many small reads and writes, transactions | OLAP: large scans and aggregations | Very high-throughput key lookups and writes |
| Query | Full SQL, indexes, joins | SQL over huge tables; no indexes needed | Lookups and scans by row key |
| Scale | Vertical (plus read replicas) | Petabytes, automatic | Petabytes, add nodes linearly |
| Latency | Milliseconds per row | Seconds per query | Single-digit milliseconds |

Rule of thumb: **application database → Cloud SQL** (or AlloyDB / Spanner at larger scale), **analytics → BigQuery**, **time-series or IoT at massive scale with key-based access → Bigtable**.

**Follow-ups:**
- When would you choose Spanner instead of Cloud SQL?
- How would you move data from Cloud SQL into BigQuery continuously?

**Difficulty:** Medium

---

### Q3: What is Bigtable, and how do you design its row key?

**Answer:**
Bigtable is a managed wide-column NoSQL database built for very high read and write throughput with low latency. Data is sorted by **row key**, which is the only index, and rows are split into tablets across nodes.

Row key design is the most important decision:
- Put the field you query by first, e.g. `device_id#reverse_timestamp`, so a device's latest readings are adjacent.
- **Avoid monotonically increasing prefixes** (plain timestamps, sequential IDs). All writes would land on one node, creating a hotspot.
- Keep keys short, and group related columns into column families.

Bigtable gives single-row atomicity only, so it isn't a fit for multi-row transactions or ad-hoc joins.

**Follow-ups:**
- How would you design a key to query "all readings for a device in the last hour"?
- How would you analyze Bigtable data with SQL?

**Difficulty:** Medium

---

### Q4: What is Dataplex?

**Answer:**
Dataplex (now Knowledge Catalog, renamed in April 2026) is Google Cloud's data governance and management layer across Cloud Storage and BigQuery. It organizes data into **lakes, zones and assets** without moving it, and provides:
- **Catalog and search** (Dataplex Catalog, formerly Data Catalog; now Knowledge Catalog), with business metadata and tags
- **Data profiling and data quality scans**, with rules and scheduled checks
- **Data lineage** across BigQuery, Dataflow, Composer and other services
- Centralized **security and policy** management across zones

It's useful when many teams share a data lake and you need discoverability, quality checks and consistent access policies.

**Follow-ups:**
- How would you use Dataplex data quality scans in a pipeline?
- How does lineage help during an incident?

**Difficulty:** Medium

---

### Q5: Explain IAM in Google Cloud: role types, hierarchy and best practices.

**Answer:**
IAM answers **who** (principal) can do **what** (role = set of permissions) on **which resource**.
- **Principals:** Google accounts, groups, service accounts, workforce or workload identities.
- **Role types:** **basic** (Owner, Editor, Viewer: too broad for production), **predefined** (e.g. `roles/bigquery.dataViewer`) and **custom** roles.
- **Hierarchy:** policies set on an organization, folder or project are **inherited** by everything below; you can also grant on individual resources such as a dataset or bucket.
- **Conditions:** grant access only under conditions, e.g. until a date or for a resource-name prefix.

Best practices: least privilege, grant to **groups** rather than individuals, one service account per workload, no service account keys (use Workload Identity), and review with IAM Recommender and audit logs.

**Follow-ups:**
- Why should a pipeline run as a service account rather than a user?
- How would you give a team read access to one BigQuery dataset only?

**Difficulty:** Easy

---

### Q6: What is PII, and how do you protect it in a GCP data platform?

**Answer:**
PII (personally identifiable information) is data that identifies a person directly (name, email, phone, national ID) or in combination with other fields (date of birth plus postcode). Protecting it on GCP:
1. **Discover:** scan Cloud Storage and BigQuery with **Sensitive Data Protection** (Cloud DLP) to find PII.
2. **Minimize and de-identify:** drop what you don't need; mask, tokenize or hash the rest (DLP de-identification, format-preserving encryption).
3. **Restrict access:** BigQuery **policy tags** for column-level security and **dynamic data masking**, **row access policies**, and authorized views.
4. **Encrypt:** encrypted at rest by default; use **CMEK** if required.
5. **Contain and audit:** VPC Service Controls against exfiltration, and Cloud Audit Logs for data access.
6. **Retention:** expiration and deletion processes for regulations such as GDPR.

**Follow-ups:**
- How would you let analysts join on email without seeing the email?
- How do you handle a "right to be forgotten" request across raw and curated layers?

**Difficulty:** Medium

---

### Q7: How do you set up logging and monitoring for data pipelines on GCP?

**Answer:**
- **Cloud Logging** collects logs from Composer, Dataflow, Dataproc, Cloud Run and functions. Write **structured (JSON) logs** with fields such as `pipeline`, `run_id` and `row_count`.
- **Cloud Monitoring** provides service metrics (Dataflow system lag, Composer task failures, Pub/Sub backlog) plus **log-based metrics** and custom metrics.
- **Alerting policies** notify through email, Slack or PagerDuty, e.g. on DAG failure, SLA miss, backlog age, or job error count.
- **BigQuery** offers `INFORMATION_SCHEMA.JOBS` for query cost and failures, and log sinks to BigQuery for long-term analysis.
- **Cloud Audit Logs** record who accessed or changed what.

Alert on things that need action (failures, SLA risk, data freshness); log the rest.

**Follow-ups:**
- How would you alert when a table hasn't been updated by 6 AM?
- How would you route all pipeline logs into BigQuery for analysis?

**Difficulty:** Medium

---

### Q8: What do VPC Service Controls protect against, and how do you roll them out without breaking pipelines?

**Answer:**
For VPC basics, see [Q50 in real-world-asked](../real-world-asked/gcp.md).

VPC Service Controls draw a **service perimeter** around projects, so that Google APIs such as BigQuery and Cloud Storage can only be used **from inside the perimeter** or through rules you allow. They stop **data exfiltration** even by someone with valid IAM permissions: for example, copying a table to a project outside the perimeter, or reading a bucket with stolen credentials from the internet.

IAM decides *who* can do something. VPC Service Controls decide *from where* and *to which projects* data can move. You need both.

Building blocks:
- **Perimeter:** the projects and the restricted services (for example `bigquery.googleapis.com`, `storage.googleapis.com`).
- **Access levels:** conditions such as corporate IP ranges or managed devices that may call in from outside.
- **Ingress rules:** allow specific identities from outside to reach specific resources inside.
- **Egress rules:** allow identities inside to reach specific projects outside, for example a shared reference-data project.

Rollout:
1. Create the perimeter in **dry-run mode**. Violations are logged but nothing is blocked.
2. Send audit logs to BigQuery and review the violations (`ingressViolations`, `egressViolations`) for a few weeks of normal runs, including monthly jobs.
3. Add ingress and egress rules for each legitimate flow, until the dry-run log is clean.
4. Enforce, one group of projects at a time, with a known way to roll back.

Common breakages: a BigQuery query joining a dataset in a project outside the perimeter, a load job from a bucket in another project, Composer or Dataflow service accounts calling APIs from outside, and BI tools connecting from the internet.

**Follow-ups:**
- Why is an ingress rule alone not enough when a query reads a dataset inside the perimeter but runs the job in a project outside it?
- How do VPC Service Controls interact with Private Google Access?

**Difficulty:** Hard

---

### Q9: How do IAM allow policies, deny policies, principal access boundaries and organization policies differ?

**Answer:**
| Control | Answers | Attached to | Example |
|---|---|---|---|
| **Allow policy** (normal IAM) | Who **can** do what on this resource? | Organization, folder, project, resource | Grant a group `roles/bigquery.dataViewer` on a dataset |
| **Deny policy** | Who **can't** use these permissions, whatever their roles say? | Organization, folder, project | Nobody except the security group may delete datasets in production |
| **Principal access boundary** | Which resources is this **principal eligible** to reach at all? | Sets of principals | Contractors' accounts can only ever reach resources in one folder |
| **Organization policy** | How may resources be **configured**? | Organization, folder, project | Only allow resources in EU regions; block service account key creation; block public buckets |

How a request is evaluated: access is granted only if the principal access boundary allows it, **no deny policy** blocks it, and **an allow policy** grants it. A deny always wins over an allow, and a deny at a higher level can't be relaxed lower down.

Organization policies are different in kind: they don't grant or block people, they restrict settings. For example, with `iam.disableServiceAccountKeyCreation`, nobody can create a key even with the right role.

Typical data-platform setup: allow policies to groups for daily access; deny policies as guardrails on destructive permissions in production; organization policies for data residency, no public access and no service account keys.

**Follow-ups:**
- How would you find out why someone gets "permission denied" when their role clearly grants the permission?
- Which organization policies would you set for a new analytics project?

**Difficulty:** Medium

---

### Q10: Which service accounts and roles would you set up for a Dataflow pipeline that reads Pub/Sub and writes BigQuery?

**Answer:**
For why pipelines use service accounts at all, see [ecosystem Q17](cloud-bigdata-ecosystem-interview-qa.md). Here the question is which roles to grant.

Use **one service account per workload**, granted only what it needs, at the **smallest scope** (topic, subscription, dataset or bucket rather than the whole project where possible).

**Worker service account** (`orders-stream@my-project.iam.gserviceaccount.com`), used by the Dataflow VMs:

| Role | Scope | Why |
|---|---|---|
| `roles/dataflow.worker` | Project | Lets workers run the job |
| `roles/pubsub.subscriber` | The subscription | Read and ack messages |
| `roles/pubsub.viewer` | The subscription | Lets the connector read subscription metadata |
| `roles/bigquery.dataEditor` | The target dataset | Write rows |
| `roles/bigquery.jobUser` | Project | Only if the pipeline runs load or query jobs |
| `roles/storage.objectAdmin` | The temp/staging bucket | Staging and temporary files |
| `roles/pubsub.publisher` | The dead-letter topic | If failed records are published |

**Launcher identity:** the CI/CD pipeline or Composer account that starts the job needs `roles/dataflow.developer` and `roles/iam.serviceAccountUser` **on the worker service account only**, so it can run jobs as that account without being able to use any other.

Practices interviewers look for:
- **No service account keys.** Composer and Dataflow use their attached accounts; CI/CD uses Workload Identity Federation; people use **impersonation** (`--impersonate-service-account`) to test with the same permissions.
- Don't use the Compute Engine default service account. It often has Editor on the project.
- Review unused permissions with the IAM recommender, and alert on new keys and role changes through audit logs.

**Follow-ups:**
- Why is granting `iam.serviceAccountUser` at project level risky?
- How would you let a developer debug the pipeline's permissions without giving them the account's key?

**Difficulty:** Medium

---

### Q11: What is Knowledge Catalog (formerly Dataplex Universal Catalog), and how is its metadata organized?

**Answer:**
Knowledge Catalog is Google Cloud's metadata catalog. It was called **Dataplex Universal Catalog** until April 2026 (and Data Catalog before that). The APIs, `gcloud dataplex` commands and IAM role names still say *Dataplex*. It **automatically** catalogs BigQuery datasets and tables, Cloud Storage, Spanner, Pub/Sub, Vertex AI and other resources, and lets you add your own sources.

Metadata model:
- **Entry:** one data asset, such as a BigQuery table.
- **Entry group:** a container of entries; it's also the access-control boundary. Google-managed groups such as `@bigquery` are filled automatically; you create your own for custom sources (for example an on-prem database).
- **Entry type:** a template saying what an entry must contain.
- **Aspect:** a structured piece of metadata attached to an entry or one of its columns, defined by an **aspect type** (a schema). Examples: "data owner and steward", "contains PII", "SLA: refreshed by 06:00".
- **Business glossary:** agreed terms ("active customer", "net revenue") linked to columns.

How a data team uses it:
- **Search and discovery:** analysts find the trusted table and its owner instead of asking in chat.
- **Governance:** aspect types make ownership and classification fields mandatory and consistent.
- **Lineage, profiling and data quality** results show next to each table.
- **Custom sources:** push metadata for systems outside Google Cloud through metadata import jobs or the API.

**Follow-ups:**
- How would you require every production table to have an owner aspect?
- How would you bring metadata from an on-prem Oracle database into the catalog?

**Difficulty:** Medium

---

### Q12: How would you add Dataplex data quality scans to a BigQuery pipeline?

**Answer:**
A **data quality scan** checks a BigQuery table against rules and records a pass or fail per rule and per scan. Rules include:
- **Not null**, **uniqueness**, **range** (for example `order_total >= 0`), **set** (a value from a list), **regex**
- **SQL row condition** (a boolean per row) and **SQL aggregate condition** (for example the row count is above 1,000)
- A **passing threshold** per rule (for example 99% of rows must pass)

```yaml
# rules.yaml, passed as --data-quality-spec-file to gcloud dataplex datascans create data-quality
rules:
  - column: order_id
    dimension: UNIQUENESS
    uniquenessExpectation: {}
  - column: order_total
    dimension: VALIDITY
    rangeExpectation:
      minValue: "0"
    threshold: 0.99
  - dimension: VALIDITY
    tableConditionExpectation:
      sqlExpression: "COUNT(*) > 1000"
```

In the pipeline:
1. **Create the scan** once, as code (`gcloud dataplex datascans create data-quality` or Terraform), with a **row filter** or incremental scanning so each run checks only the new partition.
2. **Run it after the load** from Airflow with `DataplexRunDataQualityScanOperator` (`fail_on_dq_failure=True`), so a failed check stops downstream publishing.
3. **Publish results** to a BigQuery table for trend dashboards, and show them in the catalog next to the table.
4. **Alert** the data owner on failures, and quarantine or roll back the bad partition.

Profiling scans (column statistics) help pick rules and thresholds. For which checks to build in general, see the [data quality framework question](../data-warehousing/etl-concepts-interview-qa.md) (Q9). Scans cost compute, so scan increments rather than full tables.

**Follow-ups:**
- Which checks should block the pipeline, and which should only warn?
- How would you compare this with dbt tests or Dataform assertions?

**Difficulty:** Medium

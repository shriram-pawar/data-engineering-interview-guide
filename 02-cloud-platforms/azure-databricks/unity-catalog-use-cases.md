# Unity Catalog on Azure Databricks — Use Cases, Implementation & Code

> **Last checked: November 2026** against the [Azure Databricks docs](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/). All names (`mylake`, `rg-data`, `main`, groups) are placeholders.

## What it is
Unity Catalog is Databricks' governance layer: one place for **permissions, storage access, lineage, auditing and discovery** across every workspace attached to the same regional **metastore**. Objects use a three-level name, `catalog.schema.object`, where the object can be a table, view, volume, function or model. On Azure, Unity Catalog reaches ADLS Gen2 through an **Access Connector for Azure Databricks**, whose managed identity replaces storage keys, SAS tokens and DBFS mounts.

```
Metastore (one per region)
└── Catalog            e.g. dev, prod             ← USE CATALOG
    └── Schema         e.g. bronze, silver, gold  ← USE SCHEMA
        ├── Table / View / Materialized view      ← SELECT, MODIFY
        ├── Volume (files)                        ← READ VOLUME, WRITE VOLUME
        └── Function / Model                      ← EXECUTE
Storage credential → External location (abfss:// path)  ← READ FILES, WRITE FILES, CREATE EXTERNAL TABLE
```

---

## Use Case 1: Connect a new workspace to ADLS Gen2 without keys

**Scenario**: A new Azure Databricks workspace must read the landing zone and write curated tables in an existing ADLS Gen2 account, without storing any secrets.

**Step 1: create an access connector and give its managed identity access to the storage account** (Azure CLI):
```bash
az databricks access-connector create \
  --resource-group rg-data --name ac-databricks-prod \
  --location westeurope --identity-type SystemAssigned

# Give the connector's identity data access on the storage account
az role assignment create \
  --assignee-object-id <access-connector-principal-id> \
  --assignee-principal-type ServicePrincipal \
  --role "Storage Blob Data Contributor" \
  --scope /subscriptions/<subscription-id>/resourceGroups/rg-data/providers/Microsoft.Storage/storageAccounts/mylake
```

**Step 2: register it in Unity Catalog as a storage credential** (Catalog Explorer → External data → Credentials, or the CLI):
```bash
databricks storage-credentials create --json '{
  "name": "lake_cred",
  "azure_managed_identity": {
    "access_connector_id": "/subscriptions/<subscription-id>/resourceGroups/rg-data/providers/Microsoft.Databricks/accessConnectors/ac-databricks-prod"
  }
}'
```

**Step 3: create external locations and grant them** (SQL):
```sql
CREATE EXTERNAL LOCATION landing
  URL 'abfss://landing@mylake.dfs.core.windows.net/'
  WITH (STORAGE CREDENTIAL lake_cred);

GRANT READ FILES ON EXTERNAL LOCATION landing TO `data_engineers`;
```

Engineers can now read `abfss://landing@mylake.dfs.core.windows.net/...` directly, and access is controlled by the grant, not by who knows a key.

---

## Use Case 2: Catalogs per environment and schemas per layer

**Scenario**: Separate dev and prod data, with a medallion layout, in one metastore.

```sql
-- Each catalog stores its managed tables in its own container
CREATE CATALOG IF NOT EXISTS prod MANAGED LOCATION 'abfss://prod@mylake.dfs.core.windows.net/managed';
CREATE CATALOG IF NOT EXISTS dev  MANAGED LOCATION 'abfss://dev@mylake.dfs.core.windows.net/managed';

CREATE SCHEMA IF NOT EXISTS prod.bronze;
CREATE SCHEMA IF NOT EXISTS prod.silver;
CREATE SCHEMA IF NOT EXISTS prod.gold;

-- Engineers build everything in dev; only the prod service principal writes to prod
GRANT USE CATALOG, CREATE SCHEMA ON CATALOG dev TO `data_engineers`;
GRANT USE CATALOG ON CATALOG prod TO `data_engineers`, `analysts`;
GRANT USE SCHEMA, SELECT ON SCHEMA prod.gold TO `analysts`;
GRANT ALL PRIVILEGES ON CATALOG prod TO `sp-prod-pipelines`;
```

Optional: **bind** the `prod` catalog to the production workspace only (Catalog Explorer → catalog → Workspaces), so it can't be opened from dev workspaces even by mistake.

Good practice:
- Grant to **account groups** (synced from Entra ID with SCIM or automatic identity management), never to individual users.
- Grant at the **schema** level when possible. Privileges are inherited by current and future tables.
- Make a group, not a person, the **owner** of catalogs and schemas.

---

## Use Case 3: Land raw files in a volume instead of a DBFS mount

**Scenario**: A partner drops CSV files every day. Engineers need to browse them and load them, and analysts must not see them.

```sql
CREATE EXTERNAL VOLUME prod.bronze.partner_drops
  LOCATION 'abfss://landing@mylake.dfs.core.windows.net/partner/';

GRANT READ VOLUME ON VOLUME prod.bronze.partner_drops TO `data_engineers`;
```

```python
# List and read files through the volume path
display(dbutils.fs.ls("/Volumes/prod/bronze/partner_drops/2026/12/01/"))

df = (spark.read.option("header", True)
           .csv("/Volumes/prod/bronze/partner_drops/2026/12/01/"))
```

```sql
-- Or query the files directly in SQL
SELECT * FROM read_files('/Volumes/prod/bronze/partner_drops/2026/12/01/', format => 'csv', header => true);
```

Use a **managed volume** (`CREATE VOLUME ...` with no location) for files only Databricks writes, such as checkpoints, libraries or exports.

---

## Use Case 4: Hide PII from most users with a column mask and a row filter

**Scenario**: `prod.silver.customers` has emails and customers from every region. Support staff should see only their region and masked emails. The privacy team sees everything.

```sql
CREATE FUNCTION prod.gov.mask_email(email STRING)
RETURN CASE WHEN is_account_group_member('privacy_team') THEN email
            ELSE regexp_replace(email, '^[^@]+', '****') END;

CREATE FUNCTION prod.gov.support_region(region STRING)
RETURN is_account_group_member('privacy_team')
    OR (is_account_group_member('support_west') AND region = 'West')
    OR (is_account_group_member('support_east') AND region = 'East');

ALTER TABLE prod.silver.customers ALTER COLUMN email SET MASK prod.gov.mask_email;
ALTER TABLE prod.silver.customers SET ROW FILTER prod.gov.support_region ON (region);
```

For many tables, tag PII columns with a **governed tag** and write one **ABAC policy** per schema instead (see [Databricks Q10](../../04-question-bank/databricks/databricks-interview-qa.md)).

---

## Use Case 5: Find what breaks if a source table changes (lineage and audit)

**Scenario**: The `customer_tier` column in silver is about to change. Which tables, jobs and dashboards use it?

- **Catalog Explorer → table → Lineage** shows upstream and downstream tables, notebooks, jobs and dashboards, down to column level.
- The same data is in system tables, so you can query it:

```sql
-- Everything that read prod.silver.customers in the last 30 days
SELECT DISTINCT target_table_full_name, entity_type, entity_id
FROM system.access.table_lineage
WHERE source_table_full_name = 'prod.silver.customers'
  AND event_date >= current_date() - INTERVAL 30 DAYS;

-- Who changed permissions on prod objects this week
SELECT event_time, user_identity.email, action_name, request_params
FROM system.access.audit
WHERE service_name = 'unityCatalog'
  AND action_name IN ('updatePermissions')
  AND event_date >= current_date() - INTERVAL 7 DAYS;
```

---

## Best practices
- One metastore per region. Catalogs separate environments or business units; schemas separate layers or domains.
- **Managed tables by default**, so predictive optimization and automatic liquid clustering work. Use external tables only when other tools must write the same files.
- No storage keys, SAS tokens or mounts. Use access connectors, storage credentials, external locations and volumes.
- Use clusters in **standard** or **dedicated** access mode, SQL warehouses or serverless. Legacy no-isolation clusters bypass Unity Catalog.
- Review grants with `SHOW GRANTS` and the `system.access.audit` table. Keep `ALL PRIVILEGES` for pipeline service principals and admins.

**Related questions:** [Unity Catalog questions Q8–Q12](../../04-question-bank/databricks/databricks-interview-qa.md) · [Unity Catalog in real interviews](../../04-question-bank/real-world-asked/databricks.md)

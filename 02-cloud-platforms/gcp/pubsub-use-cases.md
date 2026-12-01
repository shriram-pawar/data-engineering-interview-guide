# Pub/Sub — Use Cases, Implementation & Code

> **Last checked: December 2026** against the Pub/Sub documentation. Placeholders (`my-project`, `my-bucket`, `example.com`-style endpoints) must be replaced.

## What it is
A serverless, global **messaging service**. Publishers send messages to a **topic**; each **subscription** on that topic gets its own copy of every message and delivers it by **pull**, **push** (HTTPS), or **export** straight to BigQuery or Cloud Storage. Delivery is at least once by default, messages are kept for up to 7 days unacknowledged (topic retention up to 31 days), and it scales with no partitions or brokers to manage.

Interview questions on these topics: [Pub/Sub question bank](../../04-question-bank/gcp/pubsub-interview-qa.md).

---

## Use Case 1: Land a clickstream in BigQuery with no pipeline code

**Scenario**: A web shop sends click events as JSON. Analysts want them in BigQuery within seconds, and nobody wants to run a Dataflow job just to copy rows.

**Implementation steps**:
1. Create the target table with the columns the events carry, plus columns for Pub/Sub metadata.
2. Create the topic, a dead-letter topic, and a **BigQuery subscription** that maps JSON fields to columns.
3. Grant the Pub/Sub service agent (`service-PROJECT_NUMBER@gcp-sa-pubsub.iam.gserviceaccount.com`) `roles/bigquery.dataEditor` on the dataset.

```sql
CREATE TABLE `my-project.raw.clicks` (
  event_id STRING,
  session_id STRING,
  page STRING,
  event_ts TIMESTAMP,
  -- filled by "write metadata"
  subscription_name STRING,
  message_id STRING,
  publish_time TIMESTAMP,
  attributes JSON
)
PARTITION BY DATE(publish_time)
CLUSTER BY session_id;
```

```bash
gcloud pubsub topics create clicks
gcloud pubsub topics create clicks-dlq
gcloud pubsub subscriptions create clicks-dlq-sub --topic=clicks-dlq

gcloud pubsub subscriptions create clicks-to-bq \
  --topic=clicks \
  --bigquery-table=my-project:raw.clicks \
  --use-table-schema \
  --drop-unknown-fields \
  --write-metadata \
  --dead-letter-topic=clicks-dlq \
  --max-delivery-attempts=5
```

**Result**: Events appear in `raw.clicks` seconds after they're published. Because delivery is at least once, build the clean layer with a dedup on `message_id` (or `event_id`):

```sql
CREATE OR REPLACE VIEW `my-project.curated.clicks` AS
SELECT * EXCEPT (subscription_name, attributes)
FROM `my-project.raw.clicks`
WHERE publish_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
QUALIFY ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY publish_time) = 1;
```

---

## Use Case 2: React to files landing in Cloud Storage (fan-out with filters)

**Scenario**: Partners drop files into a landing bucket. One service validates every file; a second one only cares about refund files.

**Implementation steps**:
1. Send bucket notifications to a topic. Each new object becomes a message with attributes such as `bucketId`, `objectId` and `eventType`.
2. Create one subscription per consumer. Use a **filter** so the refunds consumer only receives matching objects.
3. Use an authenticated **push** subscription to call a Cloud Run service.

```bash
gcloud pubsub topics create landing-files

gcloud storage buckets notifications create gs://my-bucket \
  --topic=landing-files \
  --event-types=OBJECT_FINALIZE \
  --object-prefix=landing/

# Every file -> validation service (push, OIDC-authenticated)
gcloud pubsub subscriptions create validate-all \
  --topic=landing-files \
  --push-endpoint=https://file-validator-abc123-uc.a.run.app/ \
  --push-auth-service-account=pubsub-invoker@my-project.iam.gserviceaccount.com

# Only refund files -> refunds consumer (pull)
gcloud pubsub subscriptions create refunds-only \
  --topic=landing-files \
  --message-filter='hasPrefix(attributes.objectId, "landing/refunds/")'
```

**Result**: Adding a third consumer later means one more subscription, with no change to the bucket or the other consumers. Remember that filters can't be edited after creation (see [Q11](../../04-question-bank/gcp/pubsub-interview-qa.md)).

---

## Use Case 3: Publish with ordering keys and consume with flow control (Python)

**Scenario**: Order status changes (`placed` → `packed` → `delivered`) must be applied in order per order, but different orders can be processed in parallel.

```python
# publisher.py  (pip install google-cloud-pubsub)
import json

from google.cloud import pubsub_v1

publisher = pubsub_v1.PublisherClient(
    publisher_options=pubsub_v1.types.PublisherOptions(enable_message_ordering=True),
    # Ordering holds within a region, so publish through one regional endpoint
    client_options={"api_endpoint": "us-central1-pubsub.googleapis.com:443"},
)
topic_path = publisher.topic_path("my-project", "order-status")


def publish_status(order_id: str, status: str) -> None:
    data = json.dumps({"order_id": order_id, "status": status}).encode("utf-8")
    future = publisher.publish(topic_path, data, ordering_key=order_id, event_type="status_change")
    try:
        future.result(timeout=30)
    except Exception:
        # After a failure the client pauses this key; resume it before publishing again
        publisher.resume_publish(topic_path, order_id)
        raise


for status in ("placed", "packed", "delivered"):
    publish_status("A-1001", status)
```

```python
# subscriber.py
import json

from google.cloud import pubsub_v1

subscriber = pubsub_v1.SubscriberClient()
sub_path = subscriber.subscription_path("my-project", "order-status-ordered")  # created with --enable-message-ordering


def handle(message: pubsub_v1.subscriber.message.Message) -> None:
    event = json.loads(message.data)
    # Idempotent apply: only move forward, so a redelivered "packed" can't undo "delivered"
    print(f"{event['order_id']} -> {event['status']} (id {message.message_id})")
    message.ack()


flow = pubsub_v1.types.FlowControl(max_messages=200, max_bytes=50 * 1024 * 1024)
streaming_pull = subscriber.subscribe(sub_path, callback=handle, flow_control=flow)
with subscriber:
    streaming_pull.result()          # blocks; call streaming_pull.cancel() to stop
```

**Result**: Messages for `A-1001` arrive in publish order; other orders flow in parallel. Flow control caps how much each subscriber holds in memory, so you scale by adding subscriber instances.

---

## Use Case 4: Safe deploys and replay with snapshots and seek

**Scenario**: A new version of a consumer might have a bug that acks messages without processing them correctly.

```bash
# Keep acked messages so seeking back by time is possible
gcloud pubsub subscriptions update orders-sub --retain-acked-messages --message-retention-duration=3d

# Before the deploy: record the subscription's position
gcloud pubsub snapshots create orders-before-v42 --subscription=orders-sub

# ... deploy v42, discover the bug, roll back the code ...

# Rewind: everything not acked at snapshot time is delivered again
gcloud pubsub subscriptions seek orders-sub --snapshot=orders-before-v42
```

**Result**: The fixed consumer reprocesses the affected messages. This only works safely if the sink is idempotent (`MERGE` on a key, or dedup on `message_id`).

---

## Use Case 5: Archive every event to Cloud Storage

**Scenario**: Compliance wants a raw copy of all events for a year; Pub/Sub keeps messages for at most 31 days.

```bash
gcloud pubsub subscriptions create clicks-archive \
  --topic=clicks \
  --cloud-storage-bucket=my-bucket \
  --cloud-storage-file-prefix=archive/clicks/ \
  --cloud-storage-file-datetime-format=YYYY-MM-DD/hh_mm_ssZ \
  --cloud-storage-max-duration=10m \
  --cloud-storage-output-format=avro \
  --cloud-storage-write-metadata
```

**Result**: Avro files (with message ID and publish time) land in one folder per day, such as `archive/clicks/2026-12-02/`. Add a bucket lifecycle rule to move them to Coldline or Archive storage after 30 days.

---

## Monitoring

| Metric (Cloud Monitoring) | Why it matters | Example alert |
|---|---|---|
| `subscription/oldest_unacked_message_age` | How far behind consumers are | > 10 minutes for 5 minutes |
| `subscription/num_undelivered_messages` | Backlog size | Growing steadily for 30 minutes |
| `subscription/dead_letter_message_count` | Poison messages | Any increase |
| `subscription/push_request_count` (by response code) | Push endpoint errors | 5xx share above 5% |
| `topic/send_request_count` (by response code) | Publishers failing | Any non-success spike |

---

## Best practices
- **Make every consumer idempotent.** Even with exactly-once delivery, publishers can create duplicates and seeks redeliver messages.
- **Add a dead-letter topic** to every production subscription, and alert on it.
- **Put routing fields in attributes** (`event_type`, `region`) so subscriptions can filter without parsing the body.
- **Use schemas** on shared topics so bad messages are rejected at publish time.
- **Choose ordering keys with many values** (order ID, customer ID). A single hot key is limited to about 1 MBps.
- **Prefer export subscriptions** (BigQuery, Cloud Storage) when you only need to land data; use Dataflow when you need windows, joins or enrichment.
- **One service account per consumer**, with `roles/pubsub.subscriber` on its subscription only.

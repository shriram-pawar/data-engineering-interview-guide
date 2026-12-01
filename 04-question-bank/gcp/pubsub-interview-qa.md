# Pub/Sub — Interview Question Bank

> Format: Question · Answer · Follow-ups · Difficulty

---

### Q1: What is Pub/Sub, and what are its main components?

**Moved:** this question was asked in real interviews, so its answer now lives in [`real-world-asked/gcp.md`](../real-world-asked/gcp.md).

---

### Q2: What's the difference between pull and push subscriptions?

**Answer:**
- **Pull:** the subscriber requests messages (streaming pull in client libraries). It controls its own rate, and suits high throughput and Dataflow. This is the most common choice for pipelines.
- **Push:** Pub/Sub sends each message as an HTTPS POST to an endpoint (e.g. Cloud Run). A 2xx response acknowledges it. Good for serverless, event-driven handlers, and it scales with the endpoint.

There are also **export subscriptions** that write directly to **BigQuery** or **Cloud Storage** without any subscriber code.

**Follow-ups:**
- How would you secure a push endpoint?
- When would a BigQuery subscription replace a Dataflow job?

**Difficulty:** Easy

---

### Q3: What happens if a subscriber doesn't acknowledge a message?

**Answer:**
Every delivered message has an **acknowledgement deadline** (10 seconds by default, up to 600 seconds; client libraries extend it automatically while processing). If the message isn't acked before the deadline, or is nacked, Pub/Sub **redelivers** it. Unacked messages are retained (7 days by default) until they're acked or expire.

That's why subscribers must be **idempotent**: the same message can arrive more than once.

**Follow-ups:**
- What would cause the same message to be processed repeatedly?
- How do you make writes to BigQuery idempotent for redelivered messages?

**Difficulty:** Easy

---

### Q4: What delivery and ordering guarantees does Pub/Sub provide?

**Answer:**
- **At-least-once delivery** by default: duplicates are possible.
- **Exactly-once delivery** can be enabled on pull subscriptions (within a region). Acks then succeed only once, and redelivery after a successful ack doesn't happen.
- **Ordering:** no global order by default. With **ordering keys**, messages with the same key are delivered in publish order to subscriptions that enable message ordering.

Even with these features, design consumers to tolerate duplicates, e.g. by using a message ID or business key for dedupe.

**Follow-ups:**
- What's the throughput trade-off of ordering keys?
- How does Dataflow deduplicate Pub/Sub messages?

**Difficulty:** Medium

---

### Q5: What is a dead-letter topic, and how do you use it?

**Answer:**
A dead-letter topic receives messages that a subscription failed to process after a set number of delivery attempts (5–100). It stops one bad message (a "poison pill") from being retried forever and blocking progress.

Setup: create the dead-letter topic with its own subscription, set `--dead-letter-topic` and `--max-delivery-attempts` on the main subscription, and grant the Pub/Sub service account publish and subscribe permissions. Then monitor the dead-letter subscription, fix the cause, and **replay** the messages back to the main topic.

**Follow-ups:**
- What information would you add to messages to make dead-letter triage easier?
- How do retry policies (exponential backoff) interact with dead-lettering?

**Difficulty:** Medium

---

### Q6: How do you replay messages in Pub/Sub?

**Answer:**
- **Seek to a timestamp:** rewind a subscription so that messages published after that time are redelivered. This needs `retain_acked_messages` enabled, or topic message retention.
- **Snapshots:** capture a subscription's ack state before a risky deployment, then seek back to the snapshot if the new code misbehaves.
- **Topic retention** (up to 31 days) lets new subscriptions read older messages.

Replay is how you reprocess after a consumer bug, so pair it with idempotent sinks.

**Follow-ups:**
- What would you check before seeking a production subscription back by a day?
- How long does a snapshot last?

**Difficulty:** Hard

---

### Q7: How does a BigQuery subscription work, and what settings decide how messages map to table columns?

**Answer:**
A BigQuery subscription is an export subscription: Pub/Sub writes each message straight into a BigQuery table through the Storage Write API, with no subscriber code to run. The settings that matter:

| Setting | What it does |
|---|---|
| *(neither schema option)* | The whole message body lands in a single `data` column (STRING, BYTES or JSON) |
| **Use topic schema** | Fields of the topic's Avro or Protocol Buffer schema map to columns with the same names and compatible types |
| **Use table schema** | JSON message bodies map to the table's columns by name; no topic schema needed |
| **Drop unknown fields** | Fields with no matching column are discarded. Without it, such messages fail to write and stay in the backlog (or go to the dead-letter topic) |
| **Write metadata** | Adds `subscription_name`, `message_id`, `publish_time` and an `attributes` JSON column |

You can turn on only one of the two schema options.

```bash
gcloud pubsub subscriptions create clicks-to-bq \
  --topic=clicks \
  --bigquery-table=my-project:raw.clicks \
  --use-table-schema \
  --drop-unknown-fields \
  --write-metadata \
  --dead-letter-topic=clicks-dlq \
  --max-delivery-attempts=5
```

Choose it over Dataflow when you only need to land events as they arrive (no joins, windows or enrichment). Do any cleanup in BigQuery afterwards with views, scheduled queries or continuous queries. Delivery is at least once, so deduplicate on `message_id` downstream.

**Follow-ups:**
- What happens to a message whose field type doesn't match the column type?
- Which IAM role does the Pub/Sub service agent need on the table?

**Difficulty:** Medium

---

### Q8: When would you use a Cloud Storage subscription, and how does it batch messages into files?

**Answer:**
A Cloud Storage subscription writes messages into objects in a bucket, again with no subscriber code. Typical uses are a raw archive of every event (for replay or audit beyond Pub/Sub's retention) and feeding a lake that Spark or BigQuery external tables read.

Pub/Sub closes a file and starts a new one when the first batching limit is hit:
- **Max duration:** 1 to 10 minutes (default 5). This must not be longer than the subscription's ack deadline.
- **Max bytes:** optional, from about 1 KB up to 10 GiB. A single large message can push a file past it.

Output is either **text** (one message per line) or **Avro**, which can also store metadata such as message ID and publish time. You can set a filename prefix, suffix and a datetime format, so objects land under paths like `events/2026/12/02/`.

Trade-off: longer durations and bigger files are cheaper and friendlier for readers (fewer small files), but data reaches the bucket later. Pub/Sub can close a file early, so readers shouldn't assume exact file sizes.

**Follow-ups:**
- How would you make BigQuery read these files by date folder?
- When would you pick a Dataflow job writing Parquet instead?

**Difficulty:** Medium

---

### Q9: How do Pub/Sub schemas work, and how do you change a schema without breaking producers?

**Answer:**
A **schema** (Avro or Protocol Buffer) can be attached to a topic with JSON or binary encoding. Pub/Sub then **validates every publish** and rejects messages that don't conform, so bad data is stopped at the producer instead of breaking consumers.

Schemas are versioned as **revisions** (up to 20 per schema). A topic can accept a **range** of revisions (first and last allowed). A message is checked from the newest allowed revision down to the oldest, and accepted at the first match.

Safe evolution:
1. **Commit a compatible revision.** For Protocol Buffer, only add or remove optional fields. For Avro, follow Avro's resolution rules (for example, new fields need defaults).
2. **Widen the topic's range** so old and new producers both pass validation.
3. **Upgrade consumers** to read both revisions. Subscribers get the revision ID in message attributes and should decode with that writer schema.
4. **Upgrade producers**, then narrow the range to drop the old revision.

**Follow-ups:**
- What happens to a publish that matches no allowed revision?
- How does a BigQuery subscription with "use topic schema" react to a new optional field?

**Difficulty:** Medium

---

### Q10: A subscription's backlog keeps growing. How do you find out why, and what do you change?

**Answer:**
Start with two Cloud Monitoring metrics on the subscription:
- `subscription/num_undelivered_messages`: how big the backlog is.
- `subscription/oldest_unacked_message_age`: how stale it is. This is the one to alert on, because it shows the delay users actually see.

Then work out which pattern you're looking at:

| Pattern | Likely cause | Fix |
|---|---|---|
| Backlog grows steadily, acks are steady | Consumers are too slow for the publish rate | Scale subscribers out, or speed up processing (batch writes to the sink) |
| Ack rate drops, expired-ack-deadline count rises | Processing takes longer than the ack deadline, so messages are redelivered | Raise the deadline or let the client extend it; reduce work per message |
| A few messages are redelivered again and again | Poison messages | Dead-letter topic with `--max-delivery-attempts` |
| Memory errors in subscribers | Too many messages held at once | Tighten **flow control** (`max_messages`, `max_bytes`) per client |

Flow control limits how many unacked messages each client holds, so a subscriber takes only what it can process. Scale out by adding clients rather than raising the limits on one.

**Follow-ups:**
- What alert threshold would you set on the oldest unacked message age for a 5-minute SLA?
- How does Dataflow report backlog for a Pub/Sub source?

**Difficulty:** Hard

---

### Q11: How do subscription filters work, and what are their limits?

**Answer:**
A filter lets a subscription receive only messages whose **attributes** match an expression. The message body is never inspected.

```bash
gcloud pubsub subscriptions create eu-refunds \
  --topic=order-events \
  --message-filter='attributes.event_type = "refund" AND hasPrefix(attributes.region, "eu-")'
```

Rules worth knowing:
- Operators: `=`, `!=`, `:` (attribute exists), `AND`, `OR`, `NOT`, and the `hasPrefix()` function. No regular expressions.
- Maximum 256 bytes.
- **A filter can't be changed or removed** after the subscription is created. To change it, take a snapshot of the old subscription, create a new subscription with the new filter, seek it to the snapshot, then move consumers over.
- Messages that don't match are acknowledged automatically. You don't pay egress for them, but you still pay message delivery fees.

Use filters to route one topic to several consumers (for example by event type or region) without creating a topic per type. For filters on the payload, or ones longer than 256 bytes, use a single message transform.

**Follow-ups:**
- Why might one topic with filters be better than many small topics, and when not?
- How would you monitor how many messages a filter drops?

**Difficulty:** Medium

---

### Q12: You use ordering keys, and one publish fails. What happens to later messages with that key, and what throughput can one key handle?

**Answer:**
To keep order, the publisher client **stops publishing that key** after a non-retryable failure: queued messages for the key fail, and new publishes for it are rejected. Your error handler must call the client's resume method (`resume_publish(topic, ordering_key)` in Python) before that key can publish again. Other keys aren't affected. Retryable errors are retried by the client automatically.

Throughput limits:
- About **1 MBps per ordering key** for publishing.
- Total topic throughput is still bounded by the regional publish quota, so many keys scale fine; one hot key doesn't.

Design tips:
- Pick a key with many distinct values and even traffic, such as `order_id` or `customer_id`. A constant key like `"all"` serializes the whole topic.
- Order is only per key and per region. Publish all messages for a key from the same region.
- Ordered delivery still allows redelivery, and a redelivered message comes with the ones after it. Consumers must still be idempotent.

**Follow-ups:**
- Why does a redelivery with ordering keys bring later messages with it?
- How would you handle a business process that needs global order?

**Difficulty:** Hard

---

### Q13: How do you secure a push subscription that calls a Cloud Run service?

**Answer:**
1. **Deploy the service without public access** (`--no-allow-unauthenticated`).
2. **Create a dedicated service account** for the subscription and grant it `roles/run.invoker` on that service only.
3. **Turn on authentication on the push subscription.** Pub/Sub then attaches a Google-signed **OIDC token** for that account in the `Authorization` header of every request.

```bash
gcloud pubsub subscriptions create orders-push \
  --topic=orders \
  --push-endpoint=https://orders-handler-abc123-uc.a.run.app/events \
  --push-auth-service-account=pubsub-invoker@my-project.iam.gserviceaccount.com \
  --push-auth-token-audience=https://orders-handler-abc123-uc.a.run.app
```

Cloud Run checks the token before your code runs. For other endpoints, verify the token's signature, audience and service-account email in your code.

Also return 2xx only after the work is done (a 2xx is the ack), keep handlers idempotent, and add a dead-letter topic. If the endpoint expects the raw body, enable **unwrapped** delivery (`--push-no-wrapper`) instead of the default JSON envelope.

**Follow-ups:**
- Why is a push endpoint protected by a shared secret in the URL weaker than OIDC?
- How does Pub/Sub back off when the endpoint returns errors?

**Difficulty:** Medium

---

### Q14: What are single message transforms (SMTs), and when would you use one instead of Dataflow?

**Answer:**
SMTs are small transformations that Pub/Sub runs on each message, configured on a topic, a subscription or both. The current type is a **JavaScript user-defined function** that receives one message and returns it changed, or returns `null` to drop it.

- **On a topic:** runs before the message is stored, so every subscriber gets the changed version (for example, removing a sensitive field once).
- **On a subscription:** runs just before delivery, so only that consumer sees the change.

```javascript
function maskCard(message, metadata) {
  const data = JSON.parse(message.data);
  if (data.card_number) {
    data.card_number = "****" + data.card_number.slice(-4);
  }
  message.data = JSON.stringify(data);
  return message;
}
```

Limits: up to five transforms, 20 KB of code each, 500 ms per message, no external calls or imported libraries.

Use SMTs for light, stateless, per-message fixes: masking, renaming or casting fields, or filtering on the body. Use **Dataflow** for anything that needs state, windows, joins, lookups or high CPU.

**Follow-ups:**
- What happens to a message if the UDF throws an error?
- Why mask on the topic rather than on each subscription?

**Difficulty:** Medium

---

### Q15: What is an import topic, and when would you use one?

**Answer:**
An import topic is a Pub/Sub topic that **pulls data in from an outside source** for you, so you don't need a connector or custom consumer. Supported sources: **Amazon Kinesis Data Streams, Cloud Storage, Azure Event Hubs, Amazon MSK** and **Confluent Cloud**.

Typical uses:
- **Cross-cloud streaming:** events from an AWS or Azure application reach Dataflow or BigQuery on Google Cloud without a VM running a bridge.
- **Migration:** consumers move to Pub/Sub while the producers keep writing to Kinesis or Kafka, and the producers move later.
- **Files to events:** objects in a Cloud Storage bucket become messages (text split by line, or Avro).

Things to plan: authentication to the source (for AWS, a role that trusts a Google service account through identity federation), ingestion pricing per TiB on top of normal Pub/Sub costs, and platform logs that show records that couldn't be imported.

**Follow-ups:**
- How do import topics compare with running Kafka Connect?
- How do you make sure no messages are missed when converting an existing topic into an import topic?

**Difficulty:** Medium

---

### Q16: Pub/Sub or Managed Service for Apache Kafka: how do you choose?

**Answer:**
| | Pub/Sub | Managed Service for Apache Kafka |
|---|---|---|
| Model | Serverless topics and subscriptions; no partitions to manage | Kafka clusters with brokers and partitions, run by Google |
| Scaling | Automatic | You size the cluster (vCPU, memory) and partitions |
| Ordering | Per ordering key | Per partition |
| Consumers | Acks per message, subscriptions, push, export to BigQuery or Cloud Storage | Consumer groups and offsets; Kafka Connect for sinks |
| Replay | Seek by time or snapshot; topic retention up to 31 days | Rewind offsets; retention you configure |
| Best for | New Google Cloud event pipelines, fan-out, serverless consumers | Existing Kafka apps and tools, Kafka Streams, minimal code changes |

Rule of thumb: start with **Pub/Sub** for new GCP-native pipelines. Choose **Managed Kafka** when you already have Kafka producers, consumers or Connect pipelines, or need Kafka-specific features such as compacted topics.

**Pub/Sub Lite** is deprecated and being turned down. Google points its users to Managed Service for Apache Kafka or Pub/Sub.

**Follow-ups:**
- How would you move a Kafka consumer group to Pub/Sub without losing messages?
- Which one is cheaper for a small, steady stream, and why?

**Difficulty:** Medium

# iot-telemetry-lakehouse

A **simulated** IoT telemetry lakehouse on Databricks: a Python generator plays a fleet of 20 industrial sensors, Auto Loader ingests their JSON files into a bronze Delta table, Structured Streaming cleans, validates and deduplicates them into silver, and a windowed aggregation flags anomalies in gold, all governed in Unity Catalog.

> This is a portfolio simulation built on Databricks Free Edition, not a production system. The landing volume stands in for Event Hubs Capture, and streams run as `availableNow` micro-batches because Free Edition is serverless-only.

## Architecture

```mermaid
flowchart LR
    G[Python generator<br/>20 devices x 3 metrics] -->|JSON-lines files| L[(UC Volume<br/>landing/telemetry)]
    L -->|Auto Loader| B[bronze_telemetry<br/>raw strings + _ingest_ts + _source_file]
    B -->|cast, validate,<br/>10-min watermark + dedup| S[silver_telemetry]
    B -->|bad rows + dq_reason| Q[quarantine_telemetry]
    S -->|1-min tumbling windows,<br/>foreachBatch MERGE| GD[gold_device_minute<br/>avg/min/max/count + is_anomaly]
```

## What the generator injects on purpose
About 2% duplicate events, about 5% late events (2 to 20 minutes behind), out-of-order rows, null and `-999` readings, a new `battery_pct` field from batch 10 (schema drift), and 3 real temperature spikes on `dev-007` as anomaly ground truth.

## Results (15 simulated minutes)

| Layer | Result |
|---|---|
| Bronze | 915 rows from 15 files; rerunning ingested 0 new rows; `battery_pct` added automatically, 0 rows in `_rescued_data` |
| Silver | 890 valid rows, 15 duplicates removed, 0 duplicates left |
| Quarantine | 10 rows (6 `null_value`, 4 `sentinel_-999`) |
| Gold | 875 device-minute windows, 890 events; replaying the full load twice through MERGE left the row count at 875 |
| Anomalies | Exactly 3 flagged (`dev-007` temperature at 09:05, 09:06, 09:07), matching the injected spikes, 0 false positives |
| Tests | 9 pytest tests pass (generator + data-quality rules) |

## Key design choices
- **Auto Loader** with `schemaLocation` and `schemaEvolutionMode=addNewColumns`: incremental file ingestion that fails fast once on a new column, then adds it on restart.
- **Bronze keeps everything as strings**; typing happens in silver, and `_rescued_data` catches anything that doesn't fit.
- **Quarantine instead of delete**: bad rows keep a `dq_reason`, so every input row is accounted for.
- **Watermark + `dropDuplicates(device_id, event_id, event_time)`**: `event_time` in the key lets Spark expire old dedup state.
- **Valid is not the same as normal**: the 100 °C spike passes validation (it's physically possible) and is flagged as an anomaly in gold.
- **`foreachBatch` + MERGE** on (device_id, metric, window_start) makes the gold sink idempotent; silver appends use `txnAppId`/`txnVersion` so a retried batch isn't written twice.
- **Unity Catalog**: table comments, read-only `SELECT` on gold for `account users`, automatic lineage, `DESCRIBE HISTORY` audit trail.

## Screenshots
| Anomalies caught | Lineage | Delta history |
|---|---|---|
| ![anomalies](docs/images/anomalies.png) | ![lineage](docs/images/lineage.png) | ![history](docs/images/history.png) |

## Repo layout
```
generator/simulate.py     # seeded telemetry generator with defect injection
pipeline/rules.py         # data-quality rules and anomaly thresholds (pure Python)
notebooks/00_setup        # schema + volumes
notebooks/01_generate     # write batches to the landing volume
notebooks/02_bronze       # Auto Loader -> bronze
notebooks/03_silver       # cast, validate, quarantine, watermark + dedup
notebooks/04_gold         # 1-min windows, anomaly flag, MERGE + idempotency check
notebooks/05_governance   # comments, grants, history
notebooks/06_tests        # runs pytest
tests/                    # pytest tests
```

## How to run
1. Clone into a Databricks Git folder (Free Edition works).
2. Run notebooks `00` to `06` in order. In `01_generate`, write batches 0 to 9, run bronze, then write batches 10 to 14 and run bronze twice to see schema evolution.

## Platform constraints
- Free Edition is serverless-only, so every stream uses `.trigger(availableNow=True)`; `processingTime` triggers raise `INFINITE_STREAMING_TRIGGER_NOT_SUPPORTED`.
- Outbound internet is restricted, so the workspace can't reach Kafka or Event Hubs; file landing simulates Event Hubs Capture.

## What I learned
- How Auto Loader tracks files in its checkpoint, and why schema evolution deliberately fails once.
- How watermarks bound state for both dedup and windowed aggregation, and why late events still land in the right minute.
- Why MERGE in `foreachBatch` gives an idempotent sink, and how to prove it by replaying data.
- The difference between invalid data (quarantine) and unusual data (anomaly).
- Reading Delta history, including an automatic `OPTIMIZE` that compacted small files.

## Limitations and next steps
- Real source: Azure Event Hubs via its Kafka endpoint (only the connection settings change), or Event Hubs Capture to ADLS.
- Always-on processing with a Lakeflow pipeline in continuous mode instead of `availableNow` runs.
- Threshold anomaly rule today; a rolling z-score or an ML model would be next.
- Data-quality rules live in both `pipeline/rules.py` and the silver notebook; they should come from one source.
# Tier 3 — Pro

You'll learn the Iceberg internals you need to debug, tune, and operate production tables: the four metadata layers and how to read them raw; sort and zorder strategies; CoW vs MoR row-level operations; the WAP pattern with branches and tags; how concurrency really works at the catalog; the six knobs that move query latency; and the patterns you'll actually deploy — CDC ingest, batch with WAP, scheduled maintenance, multi-engine federation. You'll come out able to own an Iceberg table in production.

## Prerequisites

- Amateur tier completed. You know partitioning, compaction, expiration, catalogs.
- You're comfortable with EXPLAIN plans in any SQL engine.
- You've worked with at least one query engine in production (Spark, Trino, Athena, BigQuery, Redshift, Snowflake).

## Lessons

1. [Metadata internals](01-metadata-internals.md)
2. [Sort orders and Z-ordering](02-sort-and-zorder.md)
3. [Row-level operations: COW vs MOR](03-merge-and-row-ops.md)
4. [Branching, tagging, and WAP](04-branching-and-wap.md)
5. [Concurrent writes and optimistic concurrency](05-concurrency.md)
6. [Performance tuning](06-performance-tuning.md)
7. [Production patterns](07-production-patterns.md)

## Labs

1. [Walk the metadata, debug a table](hands-on/lab-01-metadata-walk.md)
2. [MERGE INTO with a WAP branch](hands-on/lab-02-merge-and-wap.md)
3. [End-to-end performance tuning](hands-on/lab-03-tune-it.md)

## Checkpoint

You've completed the module when you can:

- Inspect any Iceberg table from `metadata.json` down through manifests to a single data file's Parquet footer, and explain what each layer is for.
- Reach for sort/zorder, partition evolution, or compaction in response to a specific symptom (and explain why each fix matches that symptom).
- Predict whether a workload should be CoW or MoR, set the table properties, and design the compaction cadence.
- Build a WAP pipeline that lands data on a branch, runs quality checks, and either publishes or rolls back — and explain what `main` readers see throughout.
- Reason about a hot-spot table where multiple writers are competing, and decide between bigger retries, branch-per-writer, or batching.
- Triage a slow Iceberg query with the four metadata-table diagnostics, then justify which tuning step to try first.
- Describe a production deployment story — catalog choice, maintenance jobs, observability queries, and multi-engine consumers.

→ Back to the [top-level README](../README.md).

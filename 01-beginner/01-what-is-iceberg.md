# 1. What is Apache Iceberg

## The one-sentence answer

Iceberg is a *table format* — a spec for the metadata files that turn a pile of Parquet files in object storage into a real ACID table with schemas, snapshots, and time travel.

## The mental model

```
  query engine (Spark, Trino, Flink, DuckDB...)
                       │
                       ▼
              ┌────────────────┐
              │ Iceberg table  │   ◄── spec lives here
              │   format       │
              └────────────────┘
                       │
        ┌──────────────┼──────────────┐
        ▼              ▼              ▼
    metadata.json  manifest.avro   data.parquet
        (JSON)       (Avro)         (Parquet)
                       │
                       ▼
                object storage
                (S3, MinIO, GCS, ADLS)
```

A Parquet file is just rows on disk. A table format adds the bookkeeping that tells the engine *which* files belong to the table, *which* are current, *which* you can ignore for this query.

## What it replaces

| Before Iceberg | With Iceberg |
|---|---|
| Hive tables (folder-per-partition) | Catalog + metadata files |
| Schema = directory layout | Schema = explicit, evolves cleanly |
| Partition column in the path | Hidden partitioning |
| Atomic writes? Hope. | Real ACID via snapshot commit |
| Schema change = rewrite | Schema change = metadata edit |

## What it competes with

- **Delta Lake** — Databricks-led, similar feature set, transaction log format differs.
- **Hudi** — Uber-born, optimized for streaming upserts.
- **Plain Parquet on S3** — works until you need updates, ACID, or fast metadata.

Iceberg won the open-format race for new analytic systems in 2024–2025. Snowflake, Databricks, BigQuery, Redshift, Athena, Trino, Spark, Flink, DuckDB all read it.

## Why a learner should care

You will run into Iceberg the moment you touch a modern data platform. The big shift it forces on you:

- A table is not "files in a folder" any more. It is **the metadata file the catalog points to**.
- Renaming a column does not rewrite the data.
- Deleting rows does not modify files.

If those three sentences feel weird, the next four lessons fix that.

## Common pitfalls

- Treating Iceberg as a query engine. It isn't. It's a spec + libraries. You still need Spark/Trino/etc. to do work.
- Editing files in `s3://warehouse/...` by hand. The catalog will not know and your table will break.
- Mixing it up with file formats. Iceberg and Parquet are not alternatives — Iceberg *uses* Parquet.

## What's next

The three layers — catalog, metadata, data — and how a query reads them.

→ [02-three-layers.md](02-three-layers.md)

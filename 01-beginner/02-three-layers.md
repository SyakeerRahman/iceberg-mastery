# 2. The three layers

## The one-sentence answer

Every Iceberg read walks three layers — catalog → metadata file → manifests → data files — and every Iceberg write produces new files at every layer except the catalog, which just flips a pointer.

## The picture

```
catalog
  └─ namespace.table  ──▶  s3://warehouse/.../metadata/v37.metadata.json
                                      │
                                      ├─ schema  (current + history)
                                      ├─ partition specs
                                      ├─ snapshots[]
                                      └─ current-snapshot-id ──▶ snap-4203808...
                                                                       │
                                                                       ▼
                                                  s3://.../snap-4203808-...avro    (manifest list)
                                                       │
                                            ┌──────────┴──────────┐
                                            ▼                     ▼
                                       manifest-1.avro       manifest-2.avro
                                            │                     │
                                ┌───────────┼───────┐    ┌────────┼───────┐
                                ▼           ▼       ▼    ▼        ▼       ▼
                              file1.parquet ... fileN.parquet  ...
```

Three things change at write time: a new **manifest list** (one per snapshot), some new **manifest files**, and some new **data files**. The metadata file is rewritten. Then the catalog atomically points at the new metadata file.

## What lives where

| Layer | File type | What it stores |
|---|---|---|
| **Catalog** | (external system) | "Table X is currently at `metadata/v37.metadata.json`" |
| **Metadata file** | JSON | schema history, spec history, list of snapshots, current snapshot id |
| **Manifest list** | Avro | one row per manifest file in this snapshot, with partition summaries |
| **Manifest** | Avro | one row per data file, with column-level min/max stats |
| **Data file** | Parquet | the actual rows |

## What "ACID" means here

When you `INSERT INTO`:
1. Spark writes new Parquet data files.
2. Spark writes one or more manifest files referencing them.
3. Spark writes a manifest list referencing all manifests for the new snapshot.
4. Spark writes a new `vNN.metadata.json` describing the new snapshot.
5. Spark asks the **catalog** to compare-and-swap the table's current metadata pointer from `vN` to `vNN`.

Step 5 is the only mutation visible to other readers. Until it lands, every reader sees `vN`. After it lands, every reader sees `vNN`. There is no "halfway".

If two writers race, the catalog's CAS rejects the loser. The loser re-reads the new current metadata and retries (optimistic concurrency).

## What this means for queries

```sql
SELECT SUM(fare) FROM demo.nyc.taxis
WHERE pickup_ts BETWEEN '2026-01-01' AND '2026-01-07';
```

The engine:
1. Asks the **catalog** for the current metadata file.
2. Reads the **metadata file** to find the current snapshot's manifest list.
3. Reads the **manifest list**, keeping only manifests whose partition summary overlaps the date range.
4. Reads those **manifests**, keeping only data files whose `pickup_ts` min/max overlaps.
5. Reads only those **data files**.

A query that hits 1% of partitions reads ~1% of the data files. The min/max stats in manifests give you another layer of pruning on top.

## Common pitfalls

- Reaching into the warehouse path and deleting files. Manifests still reference them — queries break, sometimes silently.
- Thinking metadata files are append-only. They're rewritten every commit; old ones can be expired.
- Counting on a specific filename to be stable. Iceberg picks UUIDs — never parse them.

## What's next

What a snapshot actually is, and why every commit makes a new one.

→ [03-snapshots.md](03-snapshots.md)

# 1. Metadata internals

## The one-sentence answer

A query touches **four** files before it touches any data: `vNN.metadata.json`, the snapshot's manifest list, the relevant manifests, and finally Parquet — and knowing the format of each lets you debug planning, write tools, and reason about cost.

## The four files

### 1. `vNN.metadata.json` (JSON)

The table descriptor. Roughly:

```json
{
  "format-version": 2,
  "table-uuid": "ed5...",
  "location": "s3://warehouse/nyc/taxis",
  "current-schema-id": 3,
  "schemas": [ { "schema-id": 0, "fields": [...] }, ... ],
  "default-spec-id": 2,
  "partition-specs": [
    {"spec-id": 0, "fields": [{"source-id": 1, "name": "vendor_id", "transform": "identity"}, ...]},
    ...
  ],
  "sort-orders": [...],
  "current-snapshot-id": 4203808019283,
  "snapshots": [
    {
      "snapshot-id": 4203808019283,
      "parent-snapshot-id": 9831204017812,
      "timestamp-ms": 1747900800000,
      "summary": { "operation": "append", "added-data-files": "12", ... },
      "manifest-list": "s3://warehouse/nyc/taxis/metadata/snap-4203808-...avro",
      "schema-id": 3
    },
    ...
  ],
  "refs": {
    "main":    {"snapshot-id": 4203808019283, "type": "branch"},
    "audit":   {"snapshot-id": 9831204017812, "type": "branch", "max-ref-age-ms": 604800000},
    "release-2026-q1": {"snapshot-id": 1772819273712, "type": "tag"}
  }
}
```

You can `cat` it straight from MinIO with `mc cat`. Useful when debugging a "weird" table — start here.

### 2. Manifest list (Avro)

One row per manifest file in that snapshot. Each row has:
- `manifest_path` — where to find the manifest.
- `added_files_count`, `existing_files_count`, `deleted_files_count`.
- `partitions[]` — for each partition field, the lower/upper bound and null/NaN counts.

This is where **partition pruning** happens. The engine reads only this small file, evaluates the predicate against `partitions[i].lower/upper_bound`, and decides which manifests to open.

### 3. Manifest file (Avro)

One row per data file in this manifest. Each row has:
- `file_path`
- `file_format` (`PARQUET` typically)
- `partition` (struct of partition values for this file)
- `record_count`
- `file_size_in_bytes`
- per-column: `value_counts`, `null_value_counts`, `nan_value_counts`, `lower_bounds`, `upper_bounds`
- `content` (0=data, 1=position-delete, 2=equality-delete)

This is where **file-level pruning** happens. Min/max bounds on the filter column tell the engine to skip the data file entirely.

### 4. Data file (Parquet)

The bytes. Inside, Parquet does its own pruning at row-group level using its own footer statistics. Three layers of pruning before you decode a row group.

## Inspect from SQL

Iceberg exposes most of this through metadata tables:

```sql
SELECT * FROM demo.nyc.taxis.snapshots;
SELECT * FROM demo.nyc.taxis.manifests;
SELECT * FROM demo.nyc.taxis.files;
SELECT * FROM demo.nyc.taxis.partitions;
SELECT * FROM demo.nyc.taxis.entries;       -- raw manifest entries, including DELETED ones
SELECT * FROM demo.nyc.taxis.all_files;     -- across all snapshots
SELECT * FROM demo.nyc.taxis.all_manifests; -- across all snapshots
SELECT * FROM demo.nyc.taxis.refs;
SELECT * FROM demo.nyc.taxis.metadata_log_entries;
```

`entries` is the most powerful — it shows you every (snapshot, file) entry with `status` ∈ {EXISTING, ADDED, DELETED}. This is how Iceberg knows what each snapshot's set of live files is.

## Inspect from CLI

```bash
docker compose exec mc /usr/bin/mc cat local/warehouse/nyc/taxis/metadata/v5.metadata.json | jq .

# Avro requires a reader
docker compose exec spark-iceberg python -c "
import fastavro
with open('/tmp/snap.avro', 'rb') as f:
    for r in fastavro.reader(f): print(r)
"
```

If you ever need to dig into a corrupted table, this is how you find out what state it's in.

## The size economics

| Layer | Size per file | How many | Used to prune |
|---|---|---|---|
| metadata.json | KB–MB | ~ one per commit (old expired) | nothing — but tells you where to go |
| Manifest list | tens of KB | one per snapshot | partitions |
| Manifest | hundreds of KB | many per snapshot, group of files each | partitions + file-level min/max |
| Data file | 64–512 MB | many per partition | row groups (in Parquet) |

A planning request reads at most: metadata.json + manifest list + N manifests where N is the number of partition-overlapping manifests. For a query touching one day in a year of data: 1 + 1 + ~3 files, total ~MBs. That's why Iceberg planning scales.

## Common pitfalls

- Editing `metadata.json` by hand. Iceberg has no validation that it matches the manifests; you can break the table silently.
- Ignoring `entries` when debugging. "Why is this file still on disk?" — check `status` across snapshots.
- Assuming `files` shows everything. It shows the **current snapshot's** files. Use `all_files` for the union.

## What's next

Sort orders and z-ordering — the under-appreciated lever for query speed.

→ [02-sort-and-zorder.md](02-sort-and-zorder.md)

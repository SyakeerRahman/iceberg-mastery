# Lab 1 — Walk the metadata, debug a table

**Goal:** Inspect an Iceberg table from the four file layers up — `metadata.json`, manifest list, manifest, data file — and use that knowledge to diagnose a planted problem.

**Time:** ~35 min.

**You'll practice:** `mc cat`, `fastavro`, Iceberg metadata tables, EXPLAIN, the `entries` metadata table.

**Prereq:** Pro tier lessons 1 and 5 read. Stack running. Seeded table.

---

## Step 1 — Find the current metadata file

```bash
docker compose exec spark-iceberg spark-sql
```

```sql
SELECT file FROM demo.nyc.taxis.metadata_log_entries ORDER BY timestamp DESC LIMIT 1;
```

Copy the `s3://warehouse/nyc/taxis/metadata/vNN.metadata.json` path.

## Step 2 — Read it raw

```bash
docker compose exec mc /usr/bin/mc cat local/warehouse/nyc/taxis/metadata/vNN.metadata.json | jq .
```

Find and confirm:

- `format-version` — should be `2`.
- `current-snapshot-id` — matches the latest entry of `.snapshots`.
- `schemas[*].fields[*].id` — note these stable IDs.
- `partition-specs[*].spec-id` — see the history of partition specs.
- `snapshots[]` — the linear (or DAG) history. Find `manifest-list` paths.
- `refs` — should at least have `main`.

## Step 3 — Read the manifest list

```bash
docker compose exec spark-iceberg python -c "
import fastavro, sys
# Pick a manifest list path from above
path = '/home/iceberg/warehouse/nyc/taxis/metadata/snap-XXXX.avro'  # NOT a real path; use mc cp to fetch first
"
```

Easier — read via Spark:

```sql
SELECT * FROM demo.nyc.taxis.manifests;
```

For each row: `path`, `length`, `added_data_files_count`, `partition_summaries`. Pick one with a tight partition summary and inspect it.

## Step 4 — Read a manifest

```sql
SELECT
  status,                       -- 1=ADDED, 2=DELETED, 0=EXISTING
  file_path,
  file_format,
  partition,
  record_count,
  file_size_in_bytes,
  upper_bounds['pickup_ts']     AS pickup_ts_upper,
  lower_bounds['pickup_ts']     AS pickup_ts_lower
FROM demo.nyc.taxis.entries
WHERE manifest_path = '<the manifest path you picked>'
LIMIT 20;
```

The `entries` metadata table is the raw view, including files marked DELETED. Compare with `.files` (which hides DELETED).

## Step 5 — Verify a Parquet file directly

```bash
# Use Spark to peek
docker compose exec spark-iceberg spark-sql -e "
  SELECT * FROM parquet.\`s3a://warehouse/nyc/taxis/data/.../<some-file>.parquet\`
  LIMIT 3;
"
```

You're reading the data file directly, bypassing Iceberg. This always works — Iceberg files are plain Parquet.

## Step 6 — Plant a problem

Drop a data file from MinIO that's still referenced:

```bash
# pick any data file
docker compose exec mc /usr/bin/mc ls --recursive local/warehouse/nyc/taxis/data/ | head -3
docker compose exec mc /usr/bin/mc rm local/warehouse/nyc/taxis/data/<some>/<file>.parquet
```

## Step 7 — Diagnose

```sql
SELECT COUNT(*) FROM demo.nyc.taxis;
```

You'll get `FileNotFoundException`. Find which file:

```sql
SELECT file_path FROM demo.nyc.taxis.files;
```

Cross-reference with `mc ls --recursive`. The missing file is the one you deleted.

Recovery options:
1. Roll back to a snapshot from before the file existed (loses recent data).
2. Re-write the missing data file by re-running the source job, then `register_table` if needed.
3. Last resort: delete the table and rebuild.

## Step 8 — Reset

```bash
./scripts/reset.sh
docker compose exec spark-iceberg python /home/iceberg/scripts/seed_taxis.py
```

## Break it on purpose

1. **Manually edit `vNN.metadata.json` to remove a snapshot from the array.**
   ```bash
   docker compose exec mc /usr/bin/mc cp local/warehouse/nyc/taxis/metadata/vNN.metadata.json /tmp/m.json
   # edit /tmp/m.json (remove a snapshot)
   docker compose exec mc /usr/bin/mc cp /tmp/m.json local/warehouse/nyc/taxis/metadata/vNN.metadata.json
   ```
   Then try to query. Behavior depends on which snapshot you removed. Lesson: never edit by hand.

2. **Drop a manifest file from MinIO** without touching the metadata. Try to query. Different error class — manifest-list points at a missing manifest.

3. **Reset and run the lab clean.** The plant/break/recover loop is the muscle memory; getting good at this for real tables is the difference between a 30-minute incident and a 6-hour one.

## Checkpoint

1. What's the difference between `.files` and `.entries`?
2. If you saw `current-snapshot-id` in `metadata.json` but that snapshot wasn't in the `snapshots` array, what's broken?
3. Why can you `SELECT * FROM parquet.\`s3a://...\`` to read an Iceberg data file directly?
4. After deleting a data file by hand, what does Iceberg's pruning do — does it skip the missing file or fail?

→ Next: [lab-02-merge-and-wap.md](lab-02-merge-and-wap.md)

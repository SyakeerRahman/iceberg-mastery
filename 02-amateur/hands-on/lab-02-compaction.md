# Lab 2 — Compaction: small files in, big sorted files out

**Goal:** Produce a "small files" mess on purpose, measure it, run `rewrite_data_files` with a sort order, and see queries get faster.

**Time:** ~35 min.

**You'll practice:** `rewrite_data_files`, `WRITE ORDERED BY`, `rewrite_manifests`, before/after measurements.

**Prereq:** Amateur Lab 1 completed; table exists with mixed-spec data.

---

## Step 1 — Reset and create a streaming-like mess

```bash
./scripts/reset.sh                                           # nuke the warehouse
docker compose exec spark-iceberg python /home/iceberg/scripts/seed_taxis.py
```

Now simulate a streaming writer landing one small file at a time, 100 micro-batches:

```bash
docker compose exec spark-iceberg spark-sql
```

```sql
-- 100 tiny appends into a single partition
SET spark.sql.shuffle.partitions = 1;

WITH ids AS (SELECT explode(sequence(1, 100)) AS i)
SELECT 1 AS vendor_id, 80000000 + i AS trip_id,
       TIMESTAMP '2026-06-01 09:00:00' AS pickup_ts,
       1.0 AS trip_distance, 5.0 AS fare, 'JFK' AS pickup_zone
FROM ids;
```

That returned 100 rows but didn't insert. We want **separate snapshots**, so run this in a loop (paste it 10 times, each gives 10 files):

```sql
INSERT INTO demo.nyc.taxis SELECT 1, 80000000 + cast(rand()*1000000 AS BIGINT),
  TIMESTAMP '2026-06-01 09:00:00', 1.0, 5.0, 'JFK';
-- ↑ repeat this 20–30 times by hand (each is its own snapshot/file)
```

A faster way:

```bash
for i in $(seq 1 30); do
  docker compose exec -T spark-iceberg spark-sql -e \
    "INSERT INTO demo.nyc.taxis SELECT 1, 80000000 + $i, TIMESTAMP '2026-06-01 09:00:00', 1.0, 5.0, 'JFK';"
done
```

## Step 2 — Measure the mess

```sql
SELECT
  partition,
  COUNT(*)                                       AS file_count,
  ROUND(AVG(file_size_in_bytes) / 1024, 2)       AS avg_kb,
  ROUND(MAX(file_size_in_bytes) / 1024, 2)       AS max_kb,
  ROUND(SUM(file_size_in_bytes) / 1024 / 1024, 2) AS total_mb
FROM demo.nyc.taxis.files
GROUP BY partition
ORDER BY file_count DESC
LIMIT 5;
```

The 2026-06-01 / vendor=1 partition should now have 30+ tiny files of a few KB each.

## Step 3 — Measure planning time

```sql
SET spark.sql.adaptive.enabled = false;

-- warmup
SELECT COUNT(*) FROM demo.nyc.taxis WHERE pickup_ts BETWEEN TIMESTAMP '2026-06-01 00:00:00' AND TIMESTAMP '2026-06-02 00:00:00';

-- time it
SELECT COUNT(*), AVG(fare)
FROM demo.nyc.taxis
WHERE pickup_ts BETWEEN TIMESTAMP '2026-06-01 00:00:00' AND TIMESTAMP '2026-06-02 00:00:00';
```

Note the elapsed time at the bottom of the output (`Time taken: N.NNN seconds`). Write it down.

## Step 4 — Set a sort order and compact

```sql
ALTER TABLE demo.nyc.taxis WRITE ORDERED BY pickup_ts;

CALL demo.system.rewrite_data_files(
  table      => 'nyc.taxis',
  strategy   => 'sort',
  sort_order => 'pickup_ts ASC NULLS LAST',
  options    => map(
    'target-file-size-bytes', '67108864',     -- 64 MB
    'min-input-files', '5'
  )
);
```

It returns a row like `rewritten_data_files_count=30, added_data_files_count=1`. The 30 small files were merged into 1 (per partition that needed it).

## Step 5 — Re-measure

```sql
SELECT
  partition,
  COUNT(*)                                       AS file_count,
  ROUND(AVG(file_size_in_bytes) / 1024 / 1024, 2) AS avg_mb,
  ROUND(SUM(file_size_in_bytes) / 1024 / 1024, 2) AS total_mb
FROM demo.nyc.taxis.files
GROUP BY partition
ORDER BY file_count DESC
LIMIT 5;
```

The hot partition now has 1 file. Re-run the query from Step 3 and note the elapsed time. It should be noticeably faster, especially for cold queries.

## Step 6 — Look at what compaction did to the snapshot history

```sql
SELECT snapshot_id, committed_at, operation, summary['added-data-files'] AS added, summary['deleted-data-files'] AS deleted
FROM demo.nyc.taxis.snapshots
ORDER BY committed_at DESC
LIMIT 5;
```

The most recent snapshot is `replace` — added a few new big files, deleted many small ones. The old small files are still on disk (still referenced by older snapshots).

## Step 7 — Coalesce manifests too

```sql
SELECT path, length(added_data_files_count) AS adfc, added_data_files_count, deleted_data_files_count
FROM demo.nyc.taxis.manifests;

CALL demo.system.rewrite_manifests('nyc.taxis');

SELECT COUNT(*) FROM demo.nyc.taxis.manifests;
```

Manifest count drops. Plan time gets even better.

## Step 8 — Try `zorder` for multi-column locality

```sql
CALL demo.system.rewrite_data_files(
  table      => 'nyc.taxis',
  strategy   => 'sort',
  sort_order => 'zorder(pickup_ts, vendor_id)',
  where      => "pickup_ts >= TIMESTAMP '2026-05-01 00:00:00'"
);
```

Now queries filtering on **both** `pickup_ts` and `vendor_id` can prune well, not just one or the other.

## Break it on purpose

1. **Set the target file size to 1 MB:**
   ```sql
   CALL demo.system.rewrite_data_files(
     table   => 'nyc.taxis',
     options => map('target-file-size-bytes', '1048576')
   );
   ```
   You end up with many small files — the wrong knob defeats the purpose.

2. **Run compaction every 10 seconds in a loop.** Watch the snapshot count explode and storage grow. There's a cost to running it too often.

3. **Compact, then `expire_snapshots` with a cutoff of "now":**
   ```sql
   CALL demo.system.expire_snapshots('nyc.taxis', current_timestamp());
   ```
   Now the time-travel window is gone. Try `VERSION AS OF <old-id>` — it errors.

## Checkpoint

1. After Step 5, why is the file count low but the data row count unchanged?
2. Why doesn't the old data immediately disappear from S3 after compaction?
3. What does `WRITE ORDERED BY pickup_ts` actually do — does it sort old data?
4. When would you pick `zorder(...)` over a plain sort?

→ Next: [lab-03-maintenance.md](lab-03-maintenance.md)

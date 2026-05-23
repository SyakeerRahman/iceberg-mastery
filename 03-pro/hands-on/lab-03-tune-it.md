# Lab 3 — End-to-end performance tuning

**Goal:** Measure a slow query, identify the bottleneck (file size, sort, partition), tune each one, and quantify the win.

**Time:** ~50 min.

**You'll practice:** the full pro toolkit — file size, sort order, zorder, partition evolution, compaction, manifest rewrites, and reading EXPLAIN.

**Prereq:** All pro lessons read. Stack running. Plenty of time.

---

## Step 1 — Build a "production-shaped" dataset

```bash
./scripts/reset.sh
docker compose exec spark-iceberg python /home/iceberg/scripts/seed_taxis.py
```

That seeds 50,000 rows. Multiply to a useful scale:

```bash
docker compose exec spark-iceberg spark-sql
```

```sql
-- Append 10x the seed
INSERT INTO demo.nyc.taxis
SELECT
  vendor_id,
  trip_id + (CAST(rand() * 1000000000 AS BIGINT)) AS trip_id,
  pickup_ts + INTERVAL 1 DAYS,
  trip_distance,
  fare,
  pickup_zone
FROM demo.nyc.taxis;

-- Repeat 3 more times to get ~800k rows
INSERT INTO demo.nyc.taxis SELECT vendor_id, trip_id + CAST(rand()*1e9 AS BIGINT), pickup_ts + INTERVAL 2 DAYS, trip_distance, fare, pickup_zone FROM demo.nyc.taxis;
INSERT INTO demo.nyc.taxis SELECT vendor_id, trip_id + CAST(rand()*1e9 AS BIGINT), pickup_ts + INTERVAL 3 DAYS, trip_distance, fare, pickup_zone FROM demo.nyc.taxis;
INSERT INTO demo.nyc.taxis SELECT vendor_id, trip_id + CAST(rand()*1e9 AS BIGINT), pickup_ts + INTERVAL 4 DAYS, trip_distance, fare, pickup_zone FROM demo.nyc.taxis;

SELECT COUNT(*) FROM demo.nyc.taxis;
```

Aim for at least 500k rows.

## Step 2 — Baseline: file count and benchmark query

```sql
SELECT
  COUNT(*) AS files,
  ROUND(AVG(file_size_in_bytes)/1024/1024, 2) AS avg_mb,
  ROUND(SUM(file_size_in_bytes)/1024/1024, 2) AS total_mb
FROM demo.nyc.taxis.files;

SELECT COUNT(*) FROM demo.nyc.taxis.manifests;
```

Pick three benchmark queries:

```sql
-- Q1: a wide-range scan
SELECT vendor_id, COUNT(*), AVG(fare)
FROM demo.nyc.taxis
GROUP BY vendor_id;

-- Q2: a tight time-range filter
SELECT COUNT(*)
FROM demo.nyc.taxis
WHERE pickup_ts BETWEEN TIMESTAMP '2026-03-15 00:00:00' AND TIMESTAMP '2026-03-15 23:59:59';

-- Q3: a single-zone filter
SELECT COUNT(*) FROM demo.nyc.taxis WHERE pickup_zone = 'JFK';
```

Run each twice (cache warmup, then the timed run). Record the **Time taken** at the bottom. Save these as your baseline.

## Step 3 — Diagnose

```sql
-- File-size distribution
SELECT
  CAST(file_size_in_bytes / 1048576 AS INT) AS mb_bucket,
  COUNT(*)                                   AS files
FROM demo.nyc.taxis.files
GROUP BY 1
ORDER BY 1;

-- Skew per partition
SELECT
  partition,
  COUNT(*) AS files,
  ROUND(SUM(file_size_in_bytes)/1024/1024, 1) AS total_mb,
  ROUND(MAX(file_size_in_bytes)/1024/1024, 1) AS max_mb,
  ROUND(MIN(file_size_in_bytes)/1024/1024, 1) AS min_mb
FROM demo.nyc.taxis.files
GROUP BY partition
ORDER BY files DESC
LIMIT 10;
```

You should see lots of small files. The seed wrote with default sizes, and your multiplier added 4 more snapshots of similar shape.

## Step 4 — Fix file size with compaction

```sql
ALTER TABLE demo.nyc.taxis SET TBLPROPERTIES (
  'write.target-file-size-bytes' = '134217728'   -- 128 MB
);

CALL demo.system.rewrite_data_files(
  table   => 'nyc.taxis',
  options => map(
    'target-file-size-bytes', '134217728',
    'min-input-files',        '3'
  )
);

CALL demo.system.rewrite_manifests('nyc.taxis');

SELECT COUNT(*) AS files FROM demo.nyc.taxis.files;
SELECT COUNT(*) AS manifests FROM demo.nyc.taxis.manifests;
```

Re-run Q1, Q2, Q3. Record times. Q1 (full scan) should be modestly faster; Q2 and Q3 may or may not have improved.

## Step 5 — Add a sort order, recompact

```sql
ALTER TABLE demo.nyc.taxis WRITE ORDERED BY pickup_ts;

CALL demo.system.rewrite_data_files(
  table      => 'nyc.taxis',
  strategy   => 'sort',
  sort_order => 'pickup_ts ASC NULLS LAST',
  options    => map('target-file-size-bytes', '134217728', 'rewrite-all', 'true')
);
```

Re-run all three queries. Q2 (tight time filter) should drop significantly because file-level min/max on `pickup_ts` is now tight.

## Step 6 — Switch sort to zorder for multi-column filters

Q3 doesn't filter on `pickup_ts`, so the previous sort didn't help it. Zorder over both:

```sql
CALL demo.system.rewrite_data_files(
  table      => 'nyc.taxis',
  strategy   => 'sort',
  sort_order => 'zorder(pickup_ts, pickup_zone)',
  options    => map('rewrite-all', 'true')
);
```

Re-run Q3. Should be visibly faster. Re-run Q2 — slightly slower than pure pickup_ts sort (z-order divides locality) but still much better than baseline.

## Step 7 — Evolve the partition spec

The seed used `(vendor_id, days(pickup_ts))`. With ~5x more data, daily might be fine; but `vendor_id` has only 3 distinct values — it adds a directory level for nothing. Try without it.

```sql
ALTER TABLE demo.nyc.taxis DROP PARTITION FIELD vendor_id;

CALL demo.system.rewrite_data_files(
  table      => 'nyc.taxis',
  strategy   => 'sort',
  sort_order => 'zorder(pickup_ts, pickup_zone)',
  options    => map('rewrite-all', 'true')
);

SELECT COUNT(*) FROM (SELECT DISTINCT partition FROM demo.nyc.taxis.files);
```

Re-run Q1, Q2, Q3. Q1 should improve (fewer partitions to scan). Q2 holds. Q3 holds.

## Step 8 — Final measurements

Make a table:

| Query | Baseline | After compaction | After sort | After zorder | After repartition |
|---|---|---|---|---|---|
| Q1 (full scan)     |  |  |  |  |  |
| Q2 (time filter)   |  |  |  |  |  |
| Q3 (zone filter)   |  |  |  |  |  |

The shape you should see:
- Compaction helps everything modestly (overhead reduction).
- Sort on pickup_ts helps Q2 dramatically.
- Zorder helps Q3 dramatically without losing too much on Q2.
- Repartitioning helps Q1 (full scan) and doesn't hurt the others.

## Step 9 — Persist your tuning

```sql
ALTER TABLE demo.nyc.taxis SET TBLPROPERTIES (
  'write.target-file-size-bytes'      = '134217728',
  'write.parquet.compression-codec'   = 'zstd',
  'commit.manifest.target-size-bytes' = '8388608',
  'commit.manifest-merge.enabled'     = 'true',
  'history.expire.max-snapshot-age-ms' = '604800000',
  'history.expire.min-snapshots-to-keep' = '10'
);
```

These are now the defaults for future writes and maintenance.

## Break it on purpose

1. **Set `write.target-file-size-bytes` to 2 GB and recompact:**
   ```sql
   CALL demo.system.rewrite_data_files(table => 'nyc.taxis', options => map('target-file-size-bytes', '2147483648', 'rewrite-all', 'true'));
   ```
   Re-run Q1. It will likely slow down — too few files, low parallelism.

2. **Z-order on five columns:**
   ```sql
   -- if you have them; otherwise add nullable columns first
   CALL demo.system.rewrite_data_files(table => 'nyc.taxis', strategy => 'sort', sort_order => 'zorder(pickup_ts, pickup_zone, vendor_id, trip_distance, fare)', options => map('rewrite-all', 'true'));
   ```
   Locality smears across too many dimensions; pruning weakens for every single-column filter.

3. **Skip maintenance for a month** (simulated):
   ```sql
   -- run many small inserts
   for i in $(seq 1 50); do
     docker compose exec -T spark-iceberg spark-sql -e "INSERT INTO demo.nyc.taxis SELECT vendor_id, trip_id + $i*10, pickup_ts, trip_distance, fare, pickup_zone FROM demo.nyc.taxis LIMIT 1;"
   done
   ```
   Now run Q2 — it should slow down again. The fix: compact, expire, and `rewrite_manifests`. Quantify the regression and the recovery.

## Checkpoint

1. Why did Q2 improve dramatically after the pickup_ts sort but Q3 only improved after zorder?
2. Why does compacting to 2 GB files hurt Q1?
3. Predict (without running): if you change partitioning from `days(pickup_ts)` to `months(pickup_ts)`, what happens to Q2?
4. You inherit a slow Iceberg table. List the four metadata-table queries you'd run first to triage.

→ Done. Return to [../README.md](../README.md) for the tier checkpoint, or to the [top-level README](../../README.md) for next steps.

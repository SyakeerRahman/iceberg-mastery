# Lab 1 — Partition evolution in action

**Goal:** Start with a coarse partition spec, evolve it, and verify that old and new data coexist and prune correctly.

**Time:** ~30 min.

**You'll practice:** `PARTITIONED BY`, `ADD/REPLACE/DROP PARTITION FIELD`, reading the `partitions` metadata table, EXPLAIN plans.

**Prereq:** Beginner tier done. Stack running. Seed the data first.

---

## Step 1 — Seed a realistic dataset

```bash
docker compose exec spark-iceberg python /home/iceberg/scripts/seed_taxis.py
```

That gives you 50,000 rows partitioned by `(vendor_id, days(pickup_ts))` across ~120 days. Confirm:

```bash
docker compose exec spark-iceberg spark-sql
```

```sql
SELECT partition, file_count, ROUND(total_size_bytes / 1024 / 1024, 1) AS mb
FROM (
  SELECT partition, COUNT(*) AS file_count, SUM(file_size_in_bytes) AS total_size_bytes
  FROM demo.nyc.taxis.files
  GROUP BY partition
)
ORDER BY file_count DESC
LIMIT 10;
```

You'll see something like 360 partitions (3 vendors × 120 days), each a few rows in size. That's the *wrong* spec for this dataset — too many tiny partitions. We'll fix it.

## Step 2 — Look at the current spec

```sql
DESCRIBE EXTENDED demo.nyc.taxis;
```

Find the `Partition Spec` section. Confirm it's `vendor_id, days(pickup_ts)`.

## Step 3 — EXPLAIN a query before evolution

```sql
EXPLAIN SELECT COUNT(*) FROM demo.nyc.taxis WHERE pickup_ts >= TIMESTAMP '2026-04-01 00:00:00';
```

Look at the `BatchScan` line. Note the `Iceberg filter`. You should see the days-of-pickup_ts predicate being pushed down.

## Step 4 — Drop the over-aggressive partition field

`vendor_id` only has 3 values — fine for partitioning if you always filter on vendor, but probably overkill. Replace it with a bucket:

```sql
ALTER TABLE demo.nyc.taxis DROP PARTITION FIELD vendor_id;
ALTER TABLE demo.nyc.taxis ADD  PARTITION FIELD bucket(4, vendor_id);

DESCRIBE EXTENDED demo.nyc.taxis;
```

Now the spec is `bucket(4, vendor_id), days(pickup_ts)`. Spec history is preserved.

## Step 5 — Replace days with months for old colder data

Re-think — for this dataset, daily partitions are too fine. Switch to monthly:

```sql
ALTER TABLE demo.nyc.taxis REPLACE PARTITION FIELD days(pickup_ts) WITH months(pickup_ts);

DESCRIBE EXTENDED demo.nyc.taxis;
```

The metadata now has spec v0 (`vendor_id, days(pickup_ts)`), spec v1 (`bucket(4, vendor_id), days(pickup_ts)`), spec v2 (`bucket(4, vendor_id), months(pickup_ts)`). Old data files still live under v0. Brand-new writes will use v2.

## Step 6 — Write some new rows and observe the layering

```sql
INSERT INTO demo.nyc.taxis VALUES
  (1, 99000001, TIMESTAMP '2026-05-23 09:00:00', 4.0, 20.0, 'JFK'),
  (2, 99000002, TIMESTAMP '2026-05-23 09:01:00', 1.2, 8.5,  'Manhattan');

SELECT spec_id, partition, COUNT(*) AS files
FROM demo.nyc.taxis.files
GROUP BY spec_id, partition
ORDER BY spec_id, partition
LIMIT 20;
```

You should see files from **two different spec_ids** sharing the table. The newest ones have the new partition layout.

## Step 7 — EXPLAIN the query again

```sql
EXPLAIN SELECT COUNT(*)
FROM demo.nyc.taxis
WHERE pickup_ts BETWEEN TIMESTAMP '2026-05-01 00:00:00' AND TIMESTAMP '2026-05-31 23:59:59';

SELECT COUNT(*)
FROM demo.nyc.taxis
WHERE pickup_ts BETWEEN TIMESTAMP '2026-05-01 00:00:00' AND TIMESTAMP '2026-05-31 23:59:59';
```

The plan prunes both spec versions: old (`days`) and new (`months`). You wrote one query; Iceberg handled both layouts.

## Step 8 — Force the old data into the new spec

```sql
CALL demo.system.rewrite_data_files(
  table => 'nyc.taxis',
  options => map('partial-progress.enabled', 'true')
);

SELECT spec_id, COUNT(*) AS files
FROM demo.nyc.taxis.files
GROUP BY spec_id;
```

After this, almost everything is under the latest spec. The old specs are still in the metadata's history but no live files use them.

## Break it on purpose

1. **Add a partition field to a column that doesn't exist:**
   ```sql
   ALTER TABLE demo.nyc.taxis ADD PARTITION FIELD bucket(4, nonexistent_col);
   ```
   Errors immediately — Iceberg validates against the current schema.

2. **Add `days(pickup_ts)` back after replacing it with `months`:**
   ```sql
   ALTER TABLE demo.nyc.taxis ADD PARTITION FIELD days(pickup_ts);
   ```
   Errors — Iceberg disallows two transforms on the same source column unless you explicitly drop the conflicting one first. (Try `DROP PARTITION FIELD months(pickup_ts);` first.)

3. **Query a partition value that doesn't exist:**
   ```sql
   SELECT COUNT(*)
   FROM demo.nyc.taxis
   WHERE pickup_ts BETWEEN TIMESTAMP '2099-01-01' AND TIMESTAMP '2099-12-31';
   ```
   Returns 0. EXPLAIN it — the scan is empty because both spec partitions are pruned out.

## Checkpoint

1. After Step 6, you had data files under multiple spec_ids. How does Iceberg evaluate a `WHERE pickup_ts ...` filter across them?
2. Why does dropping `vendor_id` and adding `bucket(4, vendor_id)` not require rewriting any data files?
3. What does the `spec_id` column on `.files` tell you about file lineage?
4. After `rewrite_data_files`, why are the old spec definitions still in the metadata file even though no live files use them?

→ Next: [lab-02-compaction.md](lab-02-compaction.md)

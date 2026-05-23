# Lab 3 — Full maintenance run

**Goal:** Build a "nightly maintenance" script that compacts, rewrites manifests, expires snapshots, and removes orphan files — safely.

**Time:** ~25 min.

**You'll practice:** `expire_snapshots`, `remove_orphan_files`, dry-run discipline, before/after storage measurement.

**Prereq:** Amateur Lab 2 done. Table has multi-snapshot history.

---

## Step 1 — Measure current storage

```bash
docker compose exec mc /usr/bin/mc du --recursive local/warehouse/nyc/taxis
```

Note the bytes. We'll compare after.

```bash
docker compose exec spark-iceberg spark-sql
```

```sql
SELECT COUNT(*) FROM demo.nyc.taxis.snapshots;
SELECT COUNT(*) FROM demo.nyc.taxis.files;
SELECT COUNT(*) FROM demo.nyc.taxis.manifests;
```

Save these numbers.

## Step 2 — Look at the snapshots you'd lose

```sql
SELECT
  snapshot_id,
  committed_at,
  operation,
  CASE WHEN committed_at < current_timestamp() - interval 1 hour THEN 'WOULD EXPIRE' ELSE 'KEEP' END AS fate
FROM demo.nyc.taxis.snapshots
ORDER BY committed_at;
```

In a real lab, all the seed/compaction snapshots are from minutes ago. We'll pick a tight cutoff for the demo: "older than 5 minutes".

## Step 3 — Expire old snapshots

```sql
CALL demo.system.expire_snapshots(
  table       => 'nyc.taxis',
  older_than  => current_timestamp() - interval 5 minutes,
  retain_last => 3
);
```

The return row tells you how many snapshots, manifest lists, and data files were dropped from references. The actual file deletes happen during the call.

```sql
SELECT COUNT(*) FROM demo.nyc.taxis.snapshots;
```

Should be 3 or close to it. Try time-travelling to a snapshot id from before — it should fail.

## Step 4 — Find orphan files (dry-run first)

```sql
CALL demo.system.remove_orphan_files(
  table       => 'nyc.taxis',
  older_than  => current_timestamp() - interval 1 hour,
  dry_run     => true
);
```

If you've been running for less than an hour total, `older_than` may give an empty result. Loosen it for the lab only:

```sql
CALL demo.system.remove_orphan_files(
  table       => 'nyc.taxis',
  older_than  => current_timestamp(),
  dry_run     => true
);
```

You should see zero orphans because Iceberg is well-behaved when nothing has crashed. To create some, kill a write mid-flight:

```bash
docker compose exec spark-iceberg python -c "
from pyspark.sql import SparkSession
import os, signal
s = SparkSession.builder.getOrCreate()
# Start a big write, then we'll kill it
s.range(1_000_000).selectExpr('id as trip_id', 'cast(1 as bigint) vendor_id', 'now() pickup_ts', '1.0 trip_distance', '1.0 fare', 'JFK pickup_zone').writeTo('demo.nyc.taxis').append()
"
```

Hit Ctrl-C partway. Now re-run the dry-run — you may see orphan Parquet files.

## Step 5 — Actually remove orphans

```sql
CALL demo.system.remove_orphan_files(
  table      => 'nyc.taxis',
  older_than => current_timestamp() - interval 1 minute,
  dry_run    => false
);
```

The returned `orphan_file_locations` array shows what was deleted. Compare bucket size:

```bash
docker compose exec mc /usr/bin/mc du --recursive local/warehouse/nyc/taxis
```

## Step 6 — Make it a one-shot script

Inside `sample-project/scripts/`, create a file (you can do it from outside the container):

```sql
-- maintenance.sql
CALL demo.system.rewrite_data_files(
  table   => 'nyc.taxis',
  options => map('target-file-size-bytes', '67108864', 'min-input-files', '5')
);

CALL demo.system.rewrite_manifests('nyc.taxis');

CALL demo.system.expire_snapshots(
  table       => 'nyc.taxis',
  older_than  => current_timestamp() - interval 7 days,
  retain_last => 10
);

CALL demo.system.remove_orphan_files(
  table      => 'nyc.taxis',
  older_than => current_timestamp() - interval 3 days
);
```

Run it:

```bash
docker compose exec spark-iceberg spark-sql -f /home/iceberg/scripts/maintenance.sql
```

In production, schedule that as a daily Airflow / cron / Glue job.

## Step 7 — Set defaults so future runs need no args

```sql
ALTER TABLE demo.nyc.taxis SET TBLPROPERTIES (
  'history.expire.max-snapshot-age-ms' = '604800000',
  'history.expire.min-snapshots-to-keep' = '10',
  'commit.manifest.target-size-bytes'  = '8388608'
);
```

Next time you call `expire_snapshots('nyc.taxis')` with no args, it uses these.

## Break it on purpose

1. **Run `remove_orphan_files` with `older_than => current_timestamp() + interval 1 day`.** It will delete files from in-flight writes if any are running. Always pass a past timestamp.

2. **Expire to "now" right after a heavy compaction:**
   ```sql
   CALL demo.system.expire_snapshots('nyc.taxis', current_timestamp());
   ```
   You destroy your recovery window. If the compaction itself was buggy and produced bad files, you can no longer roll back.

3. **Skip `rewrite_manifests` for a week, then look:**
   ```sql
   SELECT COUNT(*) FROM demo.nyc.taxis.manifests;
   ```
   Heavy commit traffic leaves many small manifests. Plan time degrades; queries feel mysteriously slow even though data files are fine.

## Checkpoint

1. Why is `older_than` always required for `remove_orphan_files` in production?
2. What's the relationship between `expire_snapshots` deleting data files and `remove_orphan_files`?
3. After `expire_snapshots(... retain_last => 10)`, what's the minimum number of snapshots you'll still have if 50 existed?
4. Why does setting `history.expire.max-snapshot-age-ms` matter even if you always pass explicit args?

→ Next: [../README.md](../README.md), then [03-pro/](../../03-pro/).

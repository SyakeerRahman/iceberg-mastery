# Lab 3 — Time travel and rollback

**Goal:** Read the table as it looked at any past commit, and roll the live table back to undo a mistake.

**Time:** ~20 min.

**You'll practice:** `VERSION AS OF`, `TIMESTAMP AS OF`, `rollback_to_snapshot`, `rollback_to_timestamp`.

**Prereq:** Lab 1 + Lab 2 completed. Table has at least 5 snapshots.

---

## Step 1 — List your snapshots

```bash
docker compose exec spark-iceberg spark-sql
```

```sql
SELECT
  snapshot_id,
  committed_at,
  operation,
  summary['added-data-files']  AS files_added,
  summary['deleted-data-files'] AS files_deleted
FROM demo.nyc.taxis.snapshots
ORDER BY committed_at;
```

You should see a chain of `append` and `replace-schema` operations. Save the **third** snapshot id — call it `$S3`.

## Step 2 — Travel back

```sql
-- by id
SELECT COUNT(*) FROM demo.nyc.taxis VERSION AS OF <S3>;

-- now read current
SELECT COUNT(*) FROM demo.nyc.taxis;
```

The two counts differ — the older snapshot has fewer rows.

## Step 3 — Travel by timestamp

```sql
SELECT COUNT(*) FROM demo.nyc.taxis TIMESTAMP AS OF '2026-05-22 09:02:00';
```

Iceberg resolves the timestamp to the snapshot that was current at that wall-clock time. If you pick a timestamp older than the first snapshot, you'll get an error — there was no table then.

## Step 4 — Compare past and present in one query

```sql
WITH
  current AS (SELECT vendor_id, SUM(fare) AS revenue FROM demo.nyc.taxis GROUP BY vendor_id),
  past    AS (SELECT vendor_id, SUM(fare) AS revenue FROM demo.nyc.taxis VERSION AS OF <S3> GROUP BY vendor_id)
SELECT
  COALESCE(c.vendor_id, p.vendor_id) AS vendor_id,
  p.revenue AS revenue_then,
  c.revenue AS revenue_now,
  c.revenue - COALESCE(p.revenue, 0) AS delta
FROM current c
FULL OUTER JOIN past p ON c.vendor_id = p.vendor_id;
```

This is the kind of query that makes time travel pay for itself: diffing two points in time without restoring anything.

## Step 5 — Make a "mistake" and undo it

Pretend you ran a bad delete:

```sql
DELETE FROM demo.nyc.taxis WHERE vendor_id = 2;
SELECT COUNT(*) FROM demo.nyc.taxis;
SELECT snapshot_id, committed_at, operation FROM demo.nyc.taxis.snapshots ORDER BY committed_at DESC LIMIT 3;
```

The most recent snapshot is `delete` (or `overwrite`). The one before it has the rows you want back. Grab that id and:

```sql
CALL demo.system.rollback_to_snapshot('nyc.taxis', <id-of-snapshot-before-delete>);
SELECT COUNT(*) FROM demo.nyc.taxis;
```

Rows restored. The "bad" snapshot still exists in the history — you could roll forward again.

## Step 6 — Rollback by timestamp

```sql
CALL demo.system.rollback_to_timestamp('nyc.taxis', TIMESTAMP '2026-05-22 09:00:00');
SELECT COUNT(*) FROM demo.nyc.taxis;
```

If you pick a timestamp before the first snapshot, the call errors. Iceberg won't roll past the start of history.

## Step 7 — Examine the chain after rollback

```sql
SELECT snapshot_id, committed_at, operation, parent_id
FROM demo.nyc.taxis.snapshots
ORDER BY committed_at;
```

Note `parent_id` — the rollback didn't delete snapshots, it just appended a new one whose state matches an older one. The DAG is preserved.

## Break it on purpose

1. **Time-travel past expiry.** Run:
   ```sql
   CALL demo.system.expire_snapshots('nyc.taxis', TIMESTAMP '2099-01-01 00:00:00');
   ```
   This expires *everything* older than the year 2099 — i.e., all history. Then try:
   ```sql
   SELECT * FROM demo.nyc.taxis VERSION AS OF <some-old-id>;
   ```
   It errors. Expired snapshots cannot be time-travelled to. **This is irreversible.** Always pass a sensible cutoff like `current_timestamp() - INTERVAL 7 DAYS`.

2. **Travel before history.** Try:
   ```sql
   SELECT * FROM demo.nyc.taxis TIMESTAMP AS OF '1999-01-01 00:00:00';
   ```
   Iceberg refuses — there's no snapshot that old.

3. **Reset:** rebuild from scratch with `./scripts/reset.sh` and rerun the seed script.

## Checkpoint

1. After Step 5's rollback, how many total snapshots does the table have — one less, the same, or one more?
2. What does `TIMESTAMP AS OF` resolve to under the hood?
3. Why is `expire_snapshots` dangerous in a way that `rollback_to_snapshot` isn't?
4. If you have a snapshot from 5 minutes ago and one from 5 days ago, and you `expire_snapshots` with a cutoff of "3 days ago", which is gone and which remains?

→ Next: [../README.md](../README.md) — checkpoint for the beginner tier, then continue to [02-amateur/](../../02-amateur/).

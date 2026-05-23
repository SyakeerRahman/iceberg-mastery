# Lab 2 — MERGE INTO with a WAP branch

**Goal:** Land a CDC-style batch onto an `audit` branch, run quality checks against it, fast-forward `main` only if they pass, and observe what `main` readers see throughout.

**Time:** ~40 min.

**You'll practice:** `MERGE INTO`, `CREATE BRANCH`, branch-scoped reads, `REPLACE BRANCH`, two concurrent connections.

**Prereq:** Pro lessons 3 and 4 read. Stack running. Seeded `demo.nyc.taxis` table.

---

## Step 1 — Open two shells

You'll act as two roles:

**Shell A — "ingest"** (the writer):
```bash
docker compose exec spark-iceberg spark-sql
```

**Shell B — "reader"** (the analyst reading `main`):
```bash
docker compose exec spark-iceberg spark-sql
```

In shell B, run:
```sql
SELECT COUNT(*) FROM demo.nyc.taxis;
```
Note the number. This is "what main looks like right now". You'll re-run it as the lab proceeds.

## Step 2 — Stage a CDC batch

In **shell A**:

```sql
CREATE OR REPLACE TEMPORARY VIEW staged AS
SELECT * FROM VALUES
  (1, 10000001, TIMESTAMP '2026-05-22 09:00:00', 4.5,  21.0, 'JFK'),     -- update existing
  (1, 99999991, TIMESTAMP '2026-05-23 09:00:00', 2.0,  10.0, 'Queens'),  -- new row
  (2, 10000002, TIMESTAMP '2026-05-22 09:00:00', -1.0, -5.0, 'JFK'),     -- bad row (negative fare/distance)
  (2, 99999992, TIMESTAMP '2026-05-23 09:01:00', 3.0,  14.0, 'Bronx')    -- new row
AS t(vendor_id, trip_id, pickup_ts, trip_distance, fare, pickup_zone);

SELECT * FROM staged;
```

The third row is bad on purpose — fare and distance are negative. We want WAP to catch this before `main` sees it.

## Step 3 — Create the audit branch

```sql
ALTER TABLE demo.nyc.taxis CREATE BRANCH audit;
SELECT * FROM demo.nyc.taxis.refs;
```

The branch points at the same snapshot as `main`. No data was copied.

## Step 4 — MERGE INTO the branch

```sql
MERGE INTO demo.nyc.taxis.branch_audit t
USING staged s ON t.trip_id = s.trip_id
WHEN MATCHED
   THEN UPDATE SET t.fare = s.fare, t.trip_distance = s.trip_distance, t.pickup_zone = s.pickup_zone
WHEN NOT MATCHED
   THEN INSERT *;

SELECT snapshot_id, committed_at, operation FROM demo.nyc.taxis.snapshots ORDER BY committed_at DESC LIMIT 3;
```

You'll see a new `overwrite` (or `append`/`delete` + insert) snapshot. Critically — what does **shell B** see?

In **shell B**:
```sql
SELECT COUNT(*) FROM demo.nyc.taxis;
```

**Same as before.** `main` hasn't moved. The new commit lives on `audit`.

## Step 5 — Inspect the audit branch

In **shell A**:
```sql
-- count via branch syntax
SELECT COUNT(*) FROM demo.nyc.taxis VERSION AS OF 'audit';

-- find bad rows
SELECT trip_id, fare, trip_distance, pickup_zone
FROM demo.nyc.taxis VERSION AS OF 'audit'
WHERE fare < 0 OR trip_distance < 0;
```

You'll see the bad row.

## Step 6 — Audit checks: pass/fail

Define your gates:

```sql
WITH issues AS (
  SELECT COUNT(*) AS n
  FROM demo.nyc.taxis VERSION AS OF 'audit'
  WHERE fare < 0 OR trip_distance < 0 OR pickup_ts IS NULL
)
SELECT
  n AS bad_rows,
  CASE WHEN n = 0 THEN 'PASS' ELSE 'FAIL' END AS gate
FROM issues;
```

Result: `FAIL`. We do **not** publish.

## Step 7 — Reject and clean up

```sql
ALTER TABLE demo.nyc.taxis DROP BRANCH audit;
SELECT * FROM demo.nyc.taxis.refs;
```

`main` is untouched. `audit` is gone. The data files written for the bad batch are orphans now — `remove_orphan_files` will clean them on the next maintenance run.

In **shell B**:
```sql
SELECT COUNT(*) FROM demo.nyc.taxis;
```

Same number as the start. From `main`'s perspective, nothing happened.

## Step 8 — Fix and retry (the good path)

In **shell A**:

```sql
-- fix the staged data
CREATE OR REPLACE TEMPORARY VIEW staged AS
SELECT * FROM VALUES
  (1, 10000001, TIMESTAMP '2026-05-22 09:00:00', 4.5, 21.0, 'JFK'),
  (1, 99999991, TIMESTAMP '2026-05-23 09:00:00', 2.0, 10.0, 'Queens'),
  (2, 10000002, TIMESTAMP '2026-05-22 09:00:00', 0.5,  3.0, 'JFK'),     -- fixed
  (2, 99999992, TIMESTAMP '2026-05-23 09:01:00', 3.0, 14.0, 'Bronx')
AS t(vendor_id, trip_id, pickup_ts, trip_distance, fare, pickup_zone);

ALTER TABLE demo.nyc.taxis CREATE BRANCH audit;

MERGE INTO demo.nyc.taxis.branch_audit t
USING staged s ON t.trip_id = s.trip_id
WHEN MATCHED THEN UPDATE SET t.fare = s.fare, t.trip_distance = s.trip_distance, t.pickup_zone = s.pickup_zone
WHEN NOT MATCHED THEN INSERT *;

WITH issues AS (
  SELECT COUNT(*) AS n
  FROM demo.nyc.taxis VERSION AS OF 'audit'
  WHERE fare < 0 OR trip_distance < 0 OR pickup_ts IS NULL
)
SELECT n AS bad_rows FROM issues;
```

Result: 0 bad rows. Publish:

```sql
ALTER TABLE demo.nyc.taxis REPLACE BRANCH main AS OF VERSION (
  SELECT snapshot_id FROM demo.nyc.taxis.refs WHERE name = 'audit'
);

ALTER TABLE demo.nyc.taxis DROP BRANCH audit;
```

In **shell B**:
```sql
SELECT COUNT(*) FROM demo.nyc.taxis;
```

**Now** the count jumps — by 2 (the two new rows; the two updates didn't change row count).

## Step 9 — Tag the publish

```sql
ALTER TABLE demo.nyc.taxis CREATE TAG `published-2026-05-23` RETAIN 90 DAYS;

SELECT * FROM demo.nyc.taxis.refs;
```

You can now point auditors at `published-2026-05-23` forever (well, 90 days).

## Break it on purpose

1. **Skip the audit and publish broken data:**
   ```sql
   ALTER TABLE demo.nyc.taxis CREATE BRANCH audit;
   -- insert a bad batch directly
   INSERT INTO demo.nyc.taxis.branch_audit VALUES (1, 11111111, TIMESTAMP '2026-05-23 10:00:00', -10.0, -50.0, 'WRONG');
   ALTER TABLE demo.nyc.taxis REPLACE BRANCH main AS OF VERSION (
     SELECT snapshot_id FROM demo.nyc.taxis.refs WHERE name = 'audit'
   );
   -- main is broken
   SELECT * FROM demo.nyc.taxis WHERE fare < 0;
   ```
   Recover with rollback:
   ```sql
   CALL demo.system.rollback_to_snapshot(
     'nyc.taxis',
     (SELECT snapshot_id FROM demo.nyc.taxis.history ORDER BY made_current_at DESC LIMIT 1 OFFSET 1)
   );
   ```

2. **Replace `main` to a non-descendant snapshot.** Iceberg requires `main` to be an ancestor of the target. Try it — should error.

3. **Two simultaneous MERGEs to `main`.** Open two shells, run a MERGE in each that touches the same `trip_id`. One wins, the other gets `CommitFailedException`.

## Checkpoint

1. While the `audit` branch had the bad batch, what did shell B see and why?
2. What state did the warehouse end up in after `DROP BRANCH audit`? Are the data files gone?
3. Why is `REPLACE BRANCH main AS OF VERSION ...` an atomic publish, not a re-write?
4. If two concurrent ingestion jobs use the same `audit` branch name, what happens?

→ Next: [lab-03-tune-it.md](lab-03-tune-it.md)

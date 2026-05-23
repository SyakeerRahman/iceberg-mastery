# Lab 2 — Schema evolution without rewriting data

**Goal:** Add, drop, rename, and retype columns on a live table — and prove no Parquet file got rewritten.

**Time:** ~25 min.

**You'll practice:** `ALTER TABLE`, field IDs, reading old files through a new schema.

**Prereq:** Lab 1 completed. The `demo.nyc.taxis` table exists with rows in it.

---

## Step 1 — Record the file fingerprint

Before any schema change, capture the data files' identities. We'll compare after.

```bash
docker compose exec spark-iceberg spark-sql
```

```sql
SELECT file_path, file_size_in_bytes
FROM demo.nyc.taxis.files
ORDER BY file_path;
```

Copy the output somewhere. Each `file_path` is a UUID-named Parquet file.

## Step 2 — Add a column

```sql
ALTER TABLE demo.nyc.taxis ADD COLUMN tip DOUBLE;

DESCRIBE demo.nyc.taxis;
SELECT * FROM demo.nyc.taxis LIMIT 3;
```

`tip` is `NULL` for every existing row. **No data file was rewritten.** Verify:

```sql
SELECT file_path, file_size_in_bytes
FROM demo.nyc.taxis.files
ORDER BY file_path;
```

Same files. Same sizes.

## Step 3 — Insert a row that populates the new column

```sql
INSERT INTO demo.nyc.taxis VALUES
  (1, 3000, TIMESTAMP '2026-05-22 11:00:00', 4.0, 20.0, 'JFK', 5.0);

SELECT trip_id, fare, tip FROM demo.nyc.taxis ORDER BY trip_id DESC LIMIT 3;
```

The new row has `tip = 5.0`; older rows still show `NULL`.

## Step 4 — Add a column with a default

```sql
ALTER TABLE demo.nyc.taxis ADD COLUMN currency STRING DEFAULT 'USD';

SELECT trip_id, fare, currency FROM demo.nyc.taxis ORDER BY trip_id LIMIT 5;
```

Every row — old and new — reads as `USD`. The default is applied at read time. No data file was rewritten.

## Step 5 — Rename a column

```sql
ALTER TABLE demo.nyc.taxis RENAME COLUMN trip_distance TO distance_miles;

SELECT distance_miles FROM demo.nyc.taxis LIMIT 3;
```

The Parquet files still have the field stored under its internal **field ID**. The metadata maps the ID to the new name. Verify nothing was rewritten:

```sql
SELECT file_path, file_size_in_bytes
FROM demo.nyc.taxis.files
ORDER BY file_path;
```

## Step 6 — Drop a column, then add it back

```sql
ALTER TABLE demo.nyc.taxis DROP COLUMN pickup_zone;

SELECT * FROM demo.nyc.taxis LIMIT 3;
-- pickup_zone is gone from the result, but the bytes are still in the Parquet files

ALTER TABLE demo.nyc.taxis ADD COLUMN pickup_zone STRING;

SELECT pickup_zone FROM demo.nyc.taxis LIMIT 5;
-- all NULL — the new pickup_zone has a *new* field ID
```

This is the gotcha. Drop-then-readd does **not** repopulate the column. The new `pickup_zone` is a different field that happens to share a name with the old one.

## Step 7 — Widen a type

```sql
DESCRIBE demo.nyc.taxis;
-- note distance_miles is DOUBLE; let's pretend it was FLOAT and widen it
-- (we'll do something we can actually widen: change fare to DECIMAL...)

-- safe widening direction: integer types
-- since taxis are all DOUBLE today, let's add a column to demonstrate:
ALTER TABLE demo.nyc.taxis ADD COLUMN passenger_count INT;
INSERT INTO demo.nyc.taxis (vendor_id, trip_id, pickup_ts, distance_miles, fare, passenger_count, currency, tip, pickup_zone)
  VALUES (1, 4000, TIMESTAMP '2026-05-22 12:00:00', 6.0, 25.0, 2, 'USD', 4.0, 'JFK');

-- widen INT to BIGINT
ALTER TABLE demo.nyc.taxis ALTER COLUMN passenger_count TYPE BIGINT;

SELECT passenger_count FROM demo.nyc.taxis WHERE passenger_count IS NOT NULL;
```

The widening is a metadata edit. Reading the old `INT` Parquet bytes through a `BIGINT` schema works because Iceberg promotes at read time.

## Step 8 — Inspect the schema history

```sql
SELECT * FROM demo.nyc.taxis.snapshots WHERE operation IN ('replace-schema', 'append') ORDER BY committed_at;
```

Each `ALTER TABLE` produced a new snapshot. Iceberg keeps the schema *history* in the metadata file, so old snapshots can still be read against the schema they were written with.

## Break it on purpose

1. Try to narrow a type:
   ```sql
   ALTER TABLE demo.nyc.taxis ALTER COLUMN passenger_count TYPE INT;
   ```
   This errors. Iceberg refuses narrowing because old rows might not fit.

2. Try to change a type across families:
   ```sql
   ALTER TABLE demo.nyc.taxis ALTER COLUMN pickup_zone TYPE INT;
   ```
   Same: errors. STRING → INT is not a safe promotion.

3. Try to add a column that exists:
   ```sql
   ALTER TABLE demo.nyc.taxis ADD COLUMN tip DOUBLE;
   ```
   Errors with "column already exists". The Iceberg field-ID model still enforces unique names within the current schema.

## Checkpoint

1. After step 5, the Parquet files haven't changed. How does Spark know which column in the file is now called `distance_miles`?
2. Why does drop-then-readd of `pickup_zone` (Step 6) produce `NULL` for old rows even though the column data is still in the files?
3. What's the difference between `ADD COLUMN tip DOUBLE` and `ADD COLUMN currency STRING DEFAULT 'USD'` when an old row is read?
4. Why does widening `INT → BIGINT` work but `BIGINT → INT` fail?

→ Next: [lab-03-time-travel.md](lab-03-time-travel.md)

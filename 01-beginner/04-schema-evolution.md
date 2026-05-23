# 4. Schema evolution

## The one-sentence answer

Iceberg tracks every column by a stable integer ID, not by name or position, so adding, dropping, renaming, or reordering columns is a metadata edit and never touches a single Parquet file.

## Why the ID trick matters

A Parquet file stores column 7 as "column 7". Hive tables map "column 7" to a name based on the directory's CREATE TABLE — rename it, and old files break.

Iceberg writes each Parquet file with the **Iceberg field ID** embedded. The metadata maps `field_id → current_name`. Rename the column? Update the map. The files still say `field_id=7`, and the reader looks up the current name.

## The four moves

```sql
-- add
ALTER TABLE demo.nyc.taxis ADD COLUMN tip_amount DOUBLE;

-- drop
ALTER TABLE demo.nyc.taxis DROP COLUMN store_and_fwd_flag;

-- rename
ALTER TABLE demo.nyc.taxis RENAME COLUMN fare_amount TO fare;

-- widen the type (safe direction only)
ALTER TABLE demo.nyc.taxis ALTER COLUMN trip_distance TYPE DOUBLE;
```

Plus reorder:

```sql
ALTER TABLE demo.nyc.taxis ALTER COLUMN tip_amount AFTER fare;
ALTER TABLE demo.nyc.taxis ALTER COLUMN pickup_zone FIRST;
```

Each one is a fast metadata commit — no Parquet rewrite.

## What's *not* allowed

- Narrowing a type (DOUBLE → FLOAT, BIGINT → INT). Use a new column.
- Changing a type across families (STRING → BIGINT). Use a new column.
- Two columns with the same name. Iceberg enforces.

## What old files return after a change

| You did | Old files return |
|---|---|
| ADD COLUMN | NULL for that column |
| DROP COLUMN | Column is invisible (file still has the bytes; reader skips by ID) |
| RENAME | Same data, new name |
| Widen type | Same data, promoted at read time |

You can do all four and never run a job. That's the headline. The catalog flips, the next query sees the new schema, queries return correctly across the boundary.

## Add a column without backfilling

```sql
ALTER TABLE demo.nyc.taxis ADD COLUMN passenger_count INT;

SELECT passenger_count FROM demo.nyc.taxis WHERE trip_id < 10000;
-- all NULL — old files have no such column

INSERT INTO demo.nyc.taxis VALUES (1, 99999999, ..., 3);
-- new file has passenger_count populated

SELECT passenger_count FROM demo.nyc.taxis WHERE trip_id = 99999999;
-- returns 3
```

If you actually want old rows backfilled to a constant, do an `UPDATE` — that's a real write, not a metadata change.

## Default values

Iceberg v2 supports **initial defaults** (applied at read time to old files) and **write defaults** (applied when inserts omit the column):

```sql
ALTER TABLE demo.nyc.taxis ADD COLUMN currency STRING DEFAULT 'USD';
```

Old rows now read as `'USD'` without rewriting them. New inserts that omit `currency` also get `'USD'`.

## Verify the field IDs

```sql
DESCRIBE EXTENDED demo.nyc.taxis;
```

Look at the table properties — `current-schema` has the IDs. The IDs don't change when you rename or reorder; they only get reused when you drop *and re-add* a column.

## Common pitfalls

- Dropping then re-adding a column with the same name. New column gets a **new ID** — old files still have the old (now-orphaned) column. Reading old data does **not** repopulate the new column.
- Expecting old Parquet files to know the new column name when read by non-Iceberg tools. They don't — that's why you always go through the catalog.
- Renaming a partition column. Allowed, but the partition spec history records it; don't expect cleanup.

## What's next

Doing all of this from Spark: connect, write, read.

→ [05-reading-and-writing.md](05-reading-and-writing.md)

# 2. Partition evolution

## The one-sentence answer

You can change a table's partition spec at any time, old data keeps its old spec, new data uses the new spec, and Iceberg's planner handles both transparently.

## The picture

```
   data files written under spec v0 (PARTITIONED BY (days(ts)))
   ───────────────────────────────────────────────────────────
                 ── ALTER TABLE adds hours(ts), drops days(ts) ──
   data files written under spec v1 (PARTITIONED BY (hours(ts)))
```

Same table. Same schema. Two partition layouts coexisting. The metadata file holds **both specs**; manifests are tagged with the spec their files were written under.

## How to evolve

```sql
-- show current spec
DESCRIBE EXTENDED demo.nyc.taxis;

-- add a new partition field (keeps the old one)
ALTER TABLE demo.nyc.taxis ADD PARTITION FIELD hours(pickup_ts);

-- replace one transform with another on the same column
ALTER TABLE demo.nyc.taxis REPLACE PARTITION FIELD days(pickup_ts) WITH hours(pickup_ts);

-- drop a partition field entirely
ALTER TABLE demo.nyc.taxis DROP PARTITION FIELD vendor_id;

-- add a bucket on a high-cardinality column
ALTER TABLE demo.nyc.taxis ADD PARTITION FIELD bucket(16, trip_id);
```

Each `ALTER` is a metadata commit. No data file is touched.

## Reading across spec versions

A single query may need data from both spec v0 and spec v1. Iceberg's planner handles it: it evaluates the query's predicate against each manifest in the spec that manifest was written under, and unions the results.

You can ignore this complexity at query time. It just works.

## Writing after evolution

New writes use the **current** spec. So after evolving from `days(ts)` to `hours(ts)`:
- Old data files (one per day) keep `days=2026-05-22` in their manifest.
- New data files (one per hour) get `hours=2026-05-22-09` in their manifest.

A query that filters on `ts BETWEEN ... AND ...` prunes both, using each manifest's own partition summary.

## When to evolve

- **Volume grew.** What was fine as daily becomes too coarse — switch to hourly.
- **Cardinality estimate was wrong.** You partitioned by user_id and now have 100M partitions — replace with `bucket(N, user_id)`.
- **Query pattern shifted.** You used to filter by region; now you mostly filter by date — drop the region partition, add days(...).

If you also want the **old** data re-partitioned to the new spec, you have to actually rewrite it. The compaction procedure (next lesson) does that:

```sql
CALL demo.system.rewrite_data_files(
  table => 'nyc.taxis',
  options => map('partial-progress.enabled', 'true')
);
```

That repartitions and resorts files to match the current spec.

## Common pitfalls

- Expecting old data to magically reorganize after `ALTER`. It doesn't until you compact.
- Mixing too many specs over time. After a few evolutions, run `rewrite_data_files` to clean up.
- Adding a partition field that the queries don't actually filter on. You added metadata bloat for nothing.
- Dropping a partition field that's still in heavy use. Pruning will worsen for new data immediately.

## Inspect the spec history

```sql
SELECT * FROM demo.nyc.taxis.refs;          -- branches + tags
SELECT * FROM demo.nyc.taxis.partitions;    -- partition values seen in current snapshot
DESCRIBE EXTENDED demo.nyc.taxis;           -- current spec + properties
```

The full spec history isn't a metadata table; it's inside the `vNN.metadata.json` file. You can `cat` it from MinIO to see every `partition-spec` and `partition-specs` array.

## What's next

The small files problem and the compaction procedure that fixes it.

→ [03-compaction.md](03-compaction.md)

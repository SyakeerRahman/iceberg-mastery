# 2. Sort orders and Z-ordering

## The one-sentence answer

Partitioning prunes whole partitions; sort orders tighten the min/max stats *inside* each file so queries skip files within a partition — and zorder lets you do that for multiple columns at once.

## Why sort matters

Inside a single partition, Iceberg has min/max stats per column for each data file. If you sort by `pickup_ts` and a file holds an hour of data, that file's min and max for `pickup_ts` are tight — queries can skip it cleanly.

If the same file holds randomly-ordered rows from across the whole day, its min/max spans the day. Every file overlaps every query. Pruning doesn't trigger. You scan everything in the partition.

## Set a sort order

```sql
ALTER TABLE demo.nyc.taxis WRITE ORDERED BY pickup_ts;

-- multi-column
ALTER TABLE demo.nyc.taxis WRITE ORDERED BY pickup_ts ASC, vendor_id ASC NULLS LAST;
```

`WRITE ORDERED BY` is **the sort applied to future writes**. It does **not** sort existing data. You also need:

```sql
CALL demo.system.rewrite_data_files(
  table      => 'nyc.taxis',
  strategy   => 'sort',
  sort_order => 'pickup_ts ASC'
);
```

…to sort the existing data files via compaction.

## Pick the leading column

The first column in the sort dominates. Subsequent columns only matter when ties on the first column exist. So:

- Pick the column you filter on most often.
- Make sure it has many distinct values per partition (otherwise tie-breaking dominates and the sort is wasted).
- Time columns are usually the right answer for time-series tables.

## Z-order

A single multi-column sort like `(pickup_ts, vendor_id)` makes `pickup_ts` filters fast and `vendor_id` filters fast *only when there's also a tight pickup_ts filter*. Pure `vendor_id` filters don't prune.

Z-order interleaves the bits of multiple columns so range pruning works on **any** of them:

```sql
CALL demo.system.rewrite_data_files(
  table      => 'nyc.taxis',
  strategy   => 'sort',
  sort_order => 'zorder(pickup_ts, vendor_id, pickup_zone)'
);
```

After this, a query with just `WHERE vendor_id = 2` prunes well. So does one with just `WHERE pickup_zone = 'JFK'`. Cost: locality is split three ways, so single-column queries don't prune *as* well as a dedicated sort on that column.

Rule of thumb:
- One dominant filter column → plain sort.
- 2–3 filter columns that come up about equally → z-order on those.
- More than 3 → reduce, or partition more aggressively. Z-order with too many columns degrades.

## How to verify pruning

```sql
EXPLAIN SELECT COUNT(*) FROM demo.nyc.taxis WHERE pickup_ts BETWEEN ... AND ...;
```

Look for `files-without-stats: 0`, then count the `RangeReader` invocations or the byte total. The pre-sort vs post-sort comparison should show a sharp drop.

Better — use the runtime metrics:

```sql
SELECT * FROM demo.nyc.taxis.files
WHERE upper_bounds['pickup_ts'] >= cast(TIMESTAMP '2026-05-22 09:00:00' as STRING)
  AND lower_bounds['pickup_ts'] <  cast(TIMESTAMP '2026-05-22 10:00:00' as STRING);
```

That's the same calculation Iceberg's planner does, by hand. If the count is small, pruning works.

## Sort-order history

Iceberg tracks the sort-order history in metadata, the same way it tracks schema and spec history. Old files written under sort-order-0 stay under sort-order-0 until compacted. Plans handle the mix.

```sql
DESCRIBE EXTENDED demo.nyc.taxis;     -- shows current sort order
```

## When sort costs you

Sorted writes are slower than unsorted because the writer has to shuffle. For latency-critical streaming writers, write unsorted and sort during compaction. The query side doesn't care which job did the sorting.

## Common pitfalls

- Setting `WRITE ORDERED BY` but never running a sort compaction. Old data stays random; only brand-new files are sorted.
- Z-ordering on 6+ columns. Locality smears across too many dimensions; pruning becomes weak for every filter.
- Sorting on a column with very few distinct values (e.g. boolean flag). Doesn't help — pick a column with cardinality.
- Comparing sorted vs unsorted query times on warm caches. Always cold-bench from a fresh JVM / restart.

## What's next

Updates and deletes — copy-on-write vs merge-on-read, and when to pick each.

→ [03-merge-and-row-ops.md](03-merge-and-row-ops.md)

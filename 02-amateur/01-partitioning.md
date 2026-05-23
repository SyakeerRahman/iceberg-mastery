# 1. Partitioning and hidden partitioning

## The one-sentence answer

In Iceberg, the partition column is a *transform* of a real column, the partition value lives in the manifest (not the file path), and the user queries the real column — Iceberg figures out which partitions to read.

## Hive vs Iceberg

Hive:
```
warehouse/events/dt=2026-05-22/hour=09/...parquet

-- query MUST filter on dt to prune
SELECT * FROM events WHERE dt = '2026-05-22' AND hour = '09' AND user_id = 7;
```

Iceberg:
```
warehouse/events/data/<uuid>.parquet
(partition info stored in the manifest, not the path)

-- query filters on the natural column; Iceberg derives the partition predicate
SELECT * FROM events WHERE event_ts BETWEEN '2026-05-22 09:00:00' AND '2026-05-22 10:00:00' AND user_id = 7;
```

The Hive trap: if a user filters on the wrong derived column (a `LIKE`, a function on `dt`, a join-derived value), you scan the whole table silently. Iceberg removes the trap.

## The transforms

```sql
PARTITIONED BY (
  identity(vendor_id),       -- one partition per distinct vendor_id (default if you just write `vendor_id`)
  years(pickup_ts),          -- one partition per year
  months(pickup_ts),
  days(pickup_ts),
  hours(pickup_ts),
  bucket(16, user_id),       -- hash user_id into 16 buckets
  truncate(5, zip_code)      -- truncate to first 5 chars
)
```

You usually pick one of `years/months/days/hours` for the time column, and optionally `bucket` for a high-cardinality column you join on.

## When to partition

- Cardinality of partitions in the hundreds to low millions.
- Queries actually filter on the partition column.
- Each partition is "big enough" — target hundreds of MB to a few GB per partition.

Too few partitions and you scan too much. Too many and metadata bloats. The amateur intuition: aim for **partition count ≈ workdays of data you typically query × concurrent shards**, often days × ~10.

## Anti-patterns

- **Partitioning on a high-cardinality column directly** (`identity(user_id)` on a column with 50M values). Use `bucket(N, user_id)` instead.
- **Partitioning on a column you never filter on.** Hash-bucket only, or skip.
- **Sub-hour partitions for human-scale data.** Use `days(...)`.
- **Mixing `days(ts)` and `hours(ts)`** in the same spec. Pick the smallest grain you'll filter on.

## How Iceberg uses partition info

At plan time, for each manifest, Iceberg reads the partition summary (lower/upper bound per partition field). If the query's predicate on the natural column can't intersect, the manifest is skipped — and every data file under it. That's level-one pruning.

Level two: inside the surviving manifests, each data file has min/max stats per column. Iceberg skips data files whose min/max for the filter column can't satisfy the predicate.

Level three: inside the surviving data files, Parquet's own row-group statistics let the engine skip row groups.

## Common pitfalls

- Believing the partition column lives in the file path. It doesn't (only the data does).
- Querying `WHERE date_format(pickup_ts, ...) = '...'` instead of `WHERE pickup_ts BETWEEN ... AND ...`. The first defeats pruning even on Iceberg.
- Forgetting that `bucket(N, col)` is *not* an ordering — you can't range-prune within a bucket.

## What's next

What happens when your partition strategy was wrong — and you can fix it without rewriting history.

→ [02-partition-evolution.md](02-partition-evolution.md)

# 3. Compaction and the small files problem

## The one-sentence answer

Many small Parquet files mean slow queries; `rewrite_data_files` reads them and writes back fewer, bigger files — in one atomic snapshot, with the old files left in place until you expire them.

## Why small files hurt

For every data file a query plans to read, the engine pays:
- one S3 GET for the Parquet footer,
- one open-file syscall,
- one column-chunk decode per column,
- coordinator overhead to schedule it.

Below ~64 MB per file these overheads dominate. Streaming writers (Flink, Spark Structured Streaming) tend to land ~5 MB files. After an hour you have thousands; after a day, hundreds of thousands. Query latency goes from seconds to minutes.

## The procedure

```sql
-- defaults: target ~512 MB files, only rewrites partitions with too many small files
CALL demo.system.rewrite_data_files('nyc.taxis');

-- tune the target file size
CALL demo.system.rewrite_data_files(
  table => 'nyc.taxis',
  options => map(
    'target-file-size-bytes', '536870912',     -- 512 MB
    'min-input-files', '5'                     -- only rewrite if there are 5+ small files in a partition
  )
);

-- filter to a partition
CALL demo.system.rewrite_data_files(
  table => 'nyc.taxis',
  where => "pickup_ts >= TIMESTAMP '2026-05-01 00:00:00'"
);
```

The procedure:
1. Picks file groups (per partition) that need compaction.
2. Reads them in parallel.
3. Writes new, bigger files.
4. Commits one snapshot that swaps the manifest entries.

Old files remain on disk — they're still referenced by older snapshots. They get cleaned up by `expire_snapshots` + `remove_orphan_files` (next lesson).

## How to know you need it

```sql
SELECT
  partition,
  COUNT(*)                                   AS file_count,
  ROUND(AVG(file_size_in_bytes) / 1024 / 1024, 1) AS avg_mb,
  ROUND(SUM(file_size_in_bytes) / 1024 / 1024, 1) AS total_mb
FROM demo.nyc.taxis.files
GROUP BY partition
ORDER BY file_count DESC
LIMIT 10;
```

If `avg_mb < 64` and `file_count > 10` for any partition, you need compaction.

## Sort during compaction

The bigger payoff. Rewriting lets you also sort within files, which makes column min/max stats tighter and unlocks data-file-level pruning:

```sql
ALTER TABLE demo.nyc.taxis WRITE ORDERED BY pickup_ts;

CALL demo.system.rewrite_data_files(
  table => 'nyc.taxis',
  strategy => 'sort',
  sort_order => 'pickup_ts ASC NULLS LAST'
);
```

After this, queries filtering on `pickup_ts` can skip many more files because min/max per file is tighter.

`zorder` is also available for multi-column locality:

```sql
CALL demo.system.rewrite_data_files(
  table => 'nyc.taxis',
  strategy => 'sort',
  sort_order => 'zorder(pickup_ts, pickup_zone)'
);
```

## Rewrite manifests too

After many commits, manifests themselves get small and numerous. Plan time suffers.

```sql
CALL demo.system.rewrite_manifests('nyc.taxis');
```

Cheap, fast, run it after big compactions or weekly on busy tables.

## How much does it cost?

A compaction job reads and writes every byte it touches. On warehouse-scale tables, schedule it: nightly for most, hourly for streaming tables. Use `where => "..."` to compact only the active partitions.

## Common pitfalls

- Running compaction every commit. Wastes I/O. Let small files accumulate to ~10–50 per partition first.
- Setting `target-file-size-bytes` too high (multi-GB). Hurts parallelism for queries.
- Setting it too low (32 MB). Doesn't solve the problem.
- Compacting without sort, then wondering why queries didn't get faster. The sort is the multiplier.
- Forgetting `rewrite_manifests`. After heavy compaction, your manifest count can be worse than before.

## What's next

Compaction leaves orphan data. Expiry and orphan-file removal are the cleanup story.

→ [04-maintenance.md](04-maintenance.md)

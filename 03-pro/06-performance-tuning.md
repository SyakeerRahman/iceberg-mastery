# 6. Performance tuning

## The one-sentence answer

Iceberg has six knobs that matter — data file size, manifest size, sort order, partition spec, write format options, and scan parallelism — and the right defaults depend on your read pattern, not your write pattern.

## The knobs in priority order

### 1. Data file size

```sql
ALTER TABLE demo.nyc.taxis SET TBLPROPERTIES (
  'write.target-file-size-bytes' = '536870912'    -- 512 MB
);
```

- **128 MB** — streaming, low-latency reads, lots of parallelism.
- **256 MB** — balanced default.
- **512 MB** — analytics-heavy workloads, big reads, large files reduce overhead.
- **>1 GB** — niche; hurts parallelism for typical query engines.

This is the single biggest performance dial. Wrong setting either floods you with small files or starves parallelism.

### 2. Sort order

```sql
ALTER TABLE demo.nyc.taxis WRITE ORDERED BY pickup_ts;
```

The cheapest order-of-magnitude speedup for filter-heavy queries. See [lesson 2](02-sort-and-zorder.md).

### 3. Partition spec

Wrong spec = scanning too much or too little. See amateur [lesson 1](../02-amateur/01-partitioning.md). Rules of thumb:

- One partition column should match your most common filter (usually time).
- Partition count: aim for hundreds to low millions across the whole table; per-partition file count: dozens to a few hundred.
- Use `bucket(N, ...)` on high-cardinality join keys.

### 4. Manifest size

```sql
ALTER TABLE demo.nyc.taxis SET TBLPROPERTIES (
  'commit.manifest.target-size-bytes'             = '8388608',   -- 8 MB
  'commit.manifest-merge.enabled'                 = 'true',
  'commit.manifest.min-count-to-merge'            = '100'
);
```

Plan time is proportional to manifests read. If you're commit-heavy and never run `rewrite_manifests`, plan time degrades.

### 5. Write format options

```sql
ALTER TABLE demo.nyc.taxis SET TBLPROPERTIES (
  'write.parquet.compression-codec'   = 'zstd',      -- zstd > snappy in 2026, similar speed, smaller
  'write.parquet.row-group-size-bytes' = '8388608',  -- 8 MB row groups
  'write.parquet.page-size-bytes'      = '1048576',
  'write.parquet.dict-size-bytes'      = '2097152'
);
```

`zstd` is the right default for analytics tables. `snappy` if you have a CPU-starved reader and storage is free.

### 6. Scan parallelism

```sql
SET spark.sql.files.maxPartitionBytes = 134217728;        -- 128 MB tasks
SET spark.sql.adaptive.advisoryPartitionSizeInBytes = 134217728;
SET spark.sql.adaptive.coalescePartitions.enabled = true;
SET spark.iceberg.handle-timestamp-without-timezone = true;
```

If tasks are < 1 second, your tasks are too small. If a few tasks take 5x the others, you have skew (often a partition with much more data) — bucket-partition that column or sub-partition.

## Read-side bloom filters

For high-cardinality equality filters (e.g. `WHERE user_id = 12345`):

```sql
ALTER TABLE demo.nyc.taxis SET TBLPROPERTIES (
  'write.parquet.bloom-filter-enabled.column.user_id' = 'true',
  'write.parquet.bloom-filter-fpp.column.user_id'     = '0.05'
);
```

Bloom filters are stored in each file's footer; reads skip whole row groups for misses. Use sparingly — they add write cost and file size.

## Measuring before you tune

```sql
-- File size distribution
SELECT
  CAST(file_size_in_bytes / 1048576 AS INT)        AS mb,
  COUNT(*)                                          AS files
FROM demo.nyc.taxis.files
GROUP BY 1
ORDER BY 1;

-- Manifest count vs snapshots
SELECT
  (SELECT COUNT(*) FROM demo.nyc.taxis.manifests)  AS manifests,
  (SELECT COUNT(*) FROM demo.nyc.taxis.snapshots)  AS snapshots,
  (SELECT COUNT(*) FROM demo.nyc.taxis.files)      AS data_files;

-- Skew per partition
SELECT
  partition,
  COUNT(*)                                          AS files,
  ROUND(SUM(file_size_in_bytes) / 1024.0 / 1024, 1) AS total_mb,
  ROUND(MIN(file_size_in_bytes) / 1024.0 / 1024, 1) AS min_mb,
  ROUND(MAX(file_size_in_bytes) / 1024.0 / 1024, 1) AS max_mb,
  ROUND(AVG(file_size_in_bytes) / 1024.0 / 1024, 1) AS avg_mb
FROM demo.nyc.taxis.files
GROUP BY partition
ORDER BY total_mb DESC
LIMIT 20;
```

These three queries tell you what to fix.

## A tuning playbook

1. **Slow planning?** Check manifest count. >1000 small manifests → `rewrite_manifests`. Set `commit.manifest.target-size-bytes`.
2. **Slow scans?** Check file size distribution. Avg < 64 MB or > 1 GB → adjust target and compact.
3. **Slow filtered queries?** Check whether sort/zorder is applied. EXPLAIN should show heavy file-level pruning.
4. **Hot spot?** Check skew per partition. One huge partition → re-partition with `bucket(N, ...)` on a join key.
5. **Out of memory?** Reduce row group size, increase task count via `maxPartitionBytes`.

## What's *not* worth tuning early

- Compression algorithm. zstd vs snappy is a small constant.
- Page size. The default works.
- Bloom filters on every column. Wastes space; only for high-cardinality equality columns you actually filter on.

## Common pitfalls

- Setting all the knobs at once without measuring. You won't know what helped.
- Setting `write.target-file-size-bytes` to 2 GB "for fewer files". Hurts query parallelism.
- Forgetting that table properties are inherited by **future** writes. Compact to apply to existing files.
- Tuning a table that's actually fine — and ignoring a different table that's slow. Always start with measurements.

## What's next

Putting Iceberg in production — CDC pipelines, observability, and the ops story.

→ [07-production-patterns.md](07-production-patterns.md)

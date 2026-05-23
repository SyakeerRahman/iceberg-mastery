# 7. Production patterns

## The one-sentence answer

Iceberg in production is three things on top of "the table works": a CDC pattern (usually MERGE-on-MOR with frequent compaction), a maintenance pipeline (compact + manifest + expire + orphan), and an observability layer that turns metadata tables into alerts.

## Pattern 1 — CDC ingest

Source: Debezium → Kafka → Spark Streaming → Iceberg.

```python
src = (
    spark.readStream
         .format("kafka")
         .option("subscribe", "users.cdc")
         .load()
)

# decode JSON to columns...

(decoded.writeStream
    .foreachBatch(lambda batch_df, _id: (
        batch_df.createOrReplaceTempView("batch"),
        spark.sql("""
            MERGE INTO demo.crm.users t
            USING (SELECT * FROM batch) s
            ON t.user_id = s.user_id
            WHEN MATCHED AND s.op = 'd' THEN DELETE
            WHEN MATCHED                 THEN UPDATE SET *
            WHEN NOT MATCHED AND s.op != 'd' THEN INSERT *
        """)
    ))
    .trigger(processingTime="30 seconds")
    .start()
)
```

Table properties:

```sql
ALTER TABLE demo.crm.users SET TBLPROPERTIES (
  'write.merge.mode'                = 'merge-on-read',
  'write.update.mode'               = 'merge-on-read',
  'write.delete.mode'               = 'merge-on-read',
  'commit.retry.num-retries'        = '20',
  'write.target-file-size-bytes'    = '134217728'
);
```

Compaction every 15 minutes:

```sql
CALL demo.system.rewrite_data_files(
  table   => 'crm.users',
  where   => "updated_at >= current_timestamp() - interval 1 day",
  options => map('rewrite-delete-files', 'true')
);
```

## Pattern 2 — Batch + WAP

Source: nightly dbt run produces a staging table; you want it published atomically into the prod table after dbt's tests pass.

```sql
-- 1. dbt writes to a branch
INSERT INTO demo.analytics.daily_revenue.branch_audit
SELECT * FROM staging.daily_revenue_today;

-- 2. dbt tests run against the branch
--    `dbt test --vars '{"iceberg_branch": "audit"}'`
--    your dbt project reads VERSION AS OF 'audit' for the model under test

-- 3. publish
ALTER TABLE demo.analytics.daily_revenue
  REPLACE BRANCH main AS OF VERSION (
    SELECT snapshot_id FROM demo.analytics.daily_revenue.refs WHERE name = 'audit'
  );

ALTER TABLE demo.analytics.daily_revenue DROP BRANCH audit;
```

If tests fail, the audit branch is dropped (or kept for inspection) and `main` is untouched.

## Pattern 3 — Maintenance pipeline (cron / Airflow)

One job per table, daily:

```sql
-- compaction (recent partitions only, to bound work)
CALL demo.system.rewrite_data_files(
  table   => '${TABLE}',
  where   => "${PARTITION_COL} >= current_date - interval 7 days",
  options => map(
    'target-file-size-bytes', '536870912',
    'min-input-files',        '5'
  )
);

CALL demo.system.rewrite_manifests('${TABLE}');

CALL demo.system.expire_snapshots(
  table       => '${TABLE}',
  older_than  => current_timestamp() - interval 7 days,
  retain_last => 10
);

CALL demo.system.remove_orphan_files(
  table      => '${TABLE}',
  older_than => current_timestamp() - interval 3 days
);
```

Weekly: same but with a wider `where` so you compact older partitions too.

## Pattern 4 — Observability

Treat Iceberg's metadata tables as a free monitoring source.

Per-table dashboards from cron'd queries:

```sql
-- file count and avg size
SELECT
  current_timestamp() AS ts,
  COUNT(*)             AS file_count,
  AVG(file_size_in_bytes) / 1048576 AS avg_mb,
  SUM(file_size_in_bytes) / 1073741824 AS total_gb
FROM demo.nyc.taxis.files;

-- snapshot velocity (commits per hour over last 24h)
SELECT
  date_trunc('hour', committed_at) AS hr,
  COUNT(*)                          AS commits,
  SUM(CAST(summary['added-data-files'] AS INT)) AS files_added
FROM demo.nyc.taxis.snapshots
WHERE committed_at >= current_timestamp() - interval 24 hours
GROUP BY 1;

-- orphan-file estimate (files older than oldest snapshot reference)
-- ...you can compute this from listing the warehouse path
```

Alerts:
- File count grew >2x in a day without snapshot count growing → write pattern problem.
- Avg file size < 32 MB → compaction is falling behind.
- Snapshot count > 1000 → expiry isn't running.
- No commits in 1h on a streaming table → ingest is down.

## Pattern 5 — Multi-engine federation

Once Iceberg + REST catalog is in place, other engines just point at the same catalog:

- **Trino:** `iceberg.metastore=rest`, `iceberg.rest.uri=http://iceberg-rest:8181`.
- **DuckDB:** `INSTALL iceberg; LOAD iceberg; ATTACH ... TYPE iceberg;` then read.
- **Flink:** `'connector' = 'iceberg', 'catalog-name' = 'demo', 'catalog-type' = 'rest', 'uri' = '...'`.

Same tables. Different engines for different jobs. This is the actual payoff of the open table format.

## Schema-change deploy hygiene

Schema changes commit to the metadata file like any write. Best practices:

- Run `ALTER TABLE` from one place (a migration tool — Liquibase has support, or hand-rolled SQL in your CI).
- Test on a `dev` namespace pointed at the same catalog first.
- Keep migrations forward-compatible: add nullable columns, don't drop without a deprecation window. Readers using stale schemas via VERSION AS OF still work.

## Common pitfalls

- Skipping maintenance "until it becomes a problem". It does, suddenly, and queries go to minutes.
- Putting Iceberg writes inside long-running transactions that hold the spark context. Commits should be fast and frequent.
- Forgetting to monitor the *catalog* itself. REST server down = no table can commit. Treat it as a tier-1 service.
- Running maintenance on hundreds of tables sequentially. Parallelize per table; the catalog can take it.

## What's next

Three labs that pull this together: metadata-walk debugging, MERGE+WAP, and end-to-end performance tuning.

→ [hands-on/lab-01-metadata-walk.md](hands-on/lab-01-metadata-walk.md)

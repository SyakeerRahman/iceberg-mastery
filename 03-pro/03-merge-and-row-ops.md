# 3. Row-level operations: COW vs MOR

## The one-sentence answer

Copy-on-write rewrites whole data files when a row changes (read-cheap, write-expensive); merge-on-read writes a separate delete file and merges at query time (write-cheap, read-expensive) — pick based on your read/write ratio.

## The two modes

```
        COPY-ON-WRITE (default)              MERGE-ON-READ

  UPDATE one row:                            UPDATE one row:
  ┌─────────────┐                            ┌─────────────┐
  │ file-A.parquet (100k rows)               │ file-A.parquet (untouched)
  └─────┬───────┘                            └─────┬───────┘
        │ read all 100k                            │
        │ write new file-B with mods               │ write delete-file pointing at row N of A
        ▼                                          ▼
  ┌─────────────┐                            ┌─────────────────┐
  │ file-B.parquet (100k rows, 1 changed)    │ delete-A-row-N.parquet
  └─────────────┘                            │ insert-file.parquet (new row)
  manifest now points at B, not A            └─────────────────┘
                                             manifest references all three
                                             reader merges at scan time
```

## Set the mode

```sql
ALTER TABLE demo.nyc.taxis SET TBLPROPERTIES (
  'write.update.mode'  = 'merge-on-read',
  'write.delete.mode'  = 'merge-on-read',
  'write.merge.mode'   = 'merge-on-read'
);
```

Default is `copy-on-write` for all three.

## When COW wins

- Reads dominate writes (10:1 or more).
- Writes happen in big batches (`MERGE INTO` of 1M rows once an hour).
- Latency on the read side matters more than write throughput.
- Storage cost is fine.

## When MOR wins

- Streaming updates (CDC) at sub-minute cadence.
- Write throughput is the bottleneck.
- You compact frequently so delete files don't pile up.
- Reads can tolerate ~10–30% slowdown from merging deletes at scan.

## MERGE INTO

The workhorse for upserts:

```sql
MERGE INTO demo.nyc.taxis t
USING staging s ON t.trip_id = s.trip_id
WHEN MATCHED AND s.fare IS NULL
   THEN DELETE
WHEN MATCHED
   THEN UPDATE SET t.fare = s.fare, t.pickup_zone = s.pickup_zone
WHEN NOT MATCHED
   THEN INSERT *;
```

Iceberg implements this in either mode based on `write.merge.mode`. The SQL is identical.

## How MOR delete files work

Two kinds:

- **Position deletes.** "Row at offset 42 in file-A is deleted." Cheap to write, fast to apply at read.
- **Equality deletes.** "Any row where id=7 is deleted." Writeable without knowing where the row lives; slower at read because you compare against the predicate.

Spark writes position deletes for `DELETE`/`UPDATE`/`MERGE` against known rows. Equality deletes are mainly used by Flink streaming sinks.

## The compaction story

MOR without compaction is a trap. Every update writes a new delete file; readers merge all of them. After a million updates you have a million tiny delete files and queries slow to a crawl.

```sql
-- compaction rewrites data files AND applies pending deletes,
-- producing clean data files with the deletes baked in
CALL demo.system.rewrite_data_files(
  table   => 'nyc.taxis',
  options => map(
    'rewrite-delete-files', 'true',           -- include delete files in the rewrite
    'min-input-files',      '5'
  )
);

-- explicit delete-file compaction
CALL demo.system.rewrite_position_delete_files('nyc.taxis');
```

Plan compaction at least as often as you would for a CoW workload. For CDC-heavy MOR tables, every hour or even every 15 minutes.

## Cost model

Single-row UPDATE on a table with 1000 data files of 256 MB each:

| Mode | I/O written | I/O on next read |
|---|---|---|
| COW | 256 MB (full file rewrite) | unchanged |
| MOR | ~few KB (delete file) | unchanged (until compaction) |

MOR is 1000× cheaper on the write — until you've done 1000 updates and reads start paying the price.

## Common pitfalls

- Switching to MOR without setting up frequent compaction. Reads degrade until you do.
- Doing a million tiny updates in CoW mode. You rewrite the table a million times. Use MOR, or batch.
- Mixing modes (CoW for `UPDATE`, MOR for `MERGE`). Works, but gets confusing — pick one per table.
- Assuming `MERGE INTO` is a single transaction. It is at Iceberg's level (one snapshot), but the source `USING` query is read first, so source changes during MERGE aren't reflected.

## What's next

Branches and tags — the WAP pattern that makes data quality gating cheap.

→ [04-branching-and-wap.md](04-branching-and-wap.md)

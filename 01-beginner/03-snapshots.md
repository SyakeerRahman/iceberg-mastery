# 3. Snapshots and immutability

## The one-sentence answer

A snapshot is the table as of one commit — a manifest list plus the schema/spec it was written with — and Iceberg never modifies a snapshot, only adds new ones.

## The picture

```
snapshot 1 ── snap-aaa ── manifest-list-1 ── [m1] ── [f1, f2]
                                                 ▲
                                                 │ rows added
                                                 ▼
snapshot 2 ── snap-bbb ── manifest-list-2 ── [m1, m2] ── [f1, f2, f3, f4]
                                                            ▲
                                                            │ rows deleted (CoW rewrite)
                                                            ▼
snapshot 3 ── snap-ccc ── manifest-list-3 ── [m1', m2] ── [f5, f3, f4]
                                                             (f1, f2 unreferenced)
```

Every `INSERT`, `MERGE`, `DELETE`, `UPDATE`, or `ALTER TABLE ... ADD PARTITION FIELD` creates a snapshot.

## Inspect them

```sql
SELECT
  snapshot_id,
  committed_at,
  operation,
  summary['added-data-files']  AS files_added,
  summary['deleted-data-files'] AS files_deleted
FROM demo.nyc.taxis.snapshots
ORDER BY committed_at;
```

Output looks like:

```
snapshot_id   committed_at         operation  files_added  files_deleted
4203808...    2026-05-22 09:01:14  append     12           NULL
9831204...    2026-05-22 09:05:02  overwrite  8            12
1772819...    2026-05-22 09:10:48  delete     0            3
```

`demo.nyc.taxis.history` shows the lineage; `demo.nyc.taxis.refs` shows named refs (branches and tags).

## Time travel

```sql
-- by snapshot id
SELECT * FROM demo.nyc.taxis VERSION AS OF 4203808...;

-- by timestamp
SELECT * FROM demo.nyc.taxis TIMESTAMP AS OF '2026-05-22 09:03:00';
```

You read exactly what the table looked like at that point. The engine resolves to a snapshot id, then walks its manifest list.

## Rollback

Time travel is read-only. To make the table *itself* go back in time:

```sql
CALL demo.system.rollback_to_snapshot('nyc.taxis', 4203808...);
CALL demo.system.rollback_to_timestamp('nyc.taxis', TIMESTAMP '2026-05-22 09:00:00');
```

Both create a new snapshot whose contents match the target. The old snapshots are still in the metadata; you can roll forward again.

## Why this works at all

Data files are write-once. Manifests are write-once. Metadata files are write-once. Only the catalog's pointer mutates. That's why:

- Time travel is free — the files are already there.
- Concurrent readers never see partial state — they read whatever snapshot was current when they started.
- Rolling back is one CAS, not a restore from backup.

The cost is **garbage**. Old snapshots and the data files they uniquely reference stay on disk forever, until you expire them. Lesson 4 in the amateur tier covers maintenance.

## Common pitfalls

- Calling `expire_snapshots` aggressively, then trying to time-travel to a snapshot you just deleted. Expiry is irreversible.
- Assuming the snapshot list grows linearly. Branches mean it's a DAG.
- Confusing `rollback_to_snapshot` with `set_current_snapshot`. Both move the pointer; rollback writes a new snapshot, set_current_snapshot just flips the pointer (rarely what you want).

## What's next

How Iceberg lets you change the schema without rewriting any data.

→ [04-schema-evolution.md](04-schema-evolution.md)

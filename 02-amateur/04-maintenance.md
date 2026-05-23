# 4. Maintenance: expire, clean, repeat

## The one-sentence answer

Iceberg never deletes anything on its own — you run three procedures on a schedule (`expire_snapshots`, `remove_orphan_files`, `rewrite_manifests`) or your warehouse grows forever and queries slow down.

## The four maintenance procedures

| Procedure | What it does | When to run |
|---|---|---|
| `expire_snapshots` | Drops snapshot metadata older than a cutoff. Frees data files no other snapshot references. | Daily |
| `remove_orphan_files` | Deletes data files in the warehouse path that **no snapshot references**. Catches failed-write debris. | Weekly |
| `rewrite_manifests` | Coalesces many small manifests into fewer big ones. Speeds up planning. | After big compactions, or weekly |
| `rewrite_data_files` | Compaction (lesson 3). | Daily or hourly depending on write rate |

## Expire snapshots

```sql
-- expire snapshots older than 7 days, keep at least the last 5
CALL demo.system.expire_snapshots(
  table              => 'nyc.taxis',
  older_than         => TIMESTAMP '2026-05-15 00:00:00',
  retain_last        => 5
);
```

Defaults retain the last 1 snapshot and 5 days of history. Tune to your needs:
- **Recovery window.** If your "undo a bad batch" SLO is 24h, retain at least 48h.
- **Time travel for analytics.** Some teams keep 30 days so analysts can diff against last month.
- **Storage cost.** Long retention = more orphaned data file space.

This procedure **deletes data files** that no surviving snapshot references. After this, those snapshot IDs cannot be time-travelled to. Irreversible.

## Remove orphan files

```sql
-- dry-run first; ALWAYS
CALL demo.system.remove_orphan_files(table => 'nyc.taxis', dry_run => true);

CALL demo.system.remove_orphan_files(
  table      => 'nyc.taxis',
  older_than => TIMESTAMP '2026-05-22 00:00:00'
);
```

It lists every file under the table's warehouse path, then deletes the ones no manifest references. Use `older_than` to leave files from in-flight writes alone — otherwise you can race a concurrent writer and delete a file it's about to commit. Most teams pass `older_than = now() - 3 days`.

**Always dry-run first.** A bug, a wrong `warehouse` config, or a hand-modified path can lead to deleting live data.

## Rewrite manifests

```sql
CALL demo.system.rewrite_manifests('nyc.taxis');
```

No real risk here — it produces a new snapshot containing the same data files via fewer manifests. Old manifests are garbage-collected by the next `expire_snapshots`.

## Putting it together: a nightly job

```sql
-- 1. Compact recent partitions
CALL demo.system.rewrite_data_files(
  table   => 'nyc.taxis',
  where   => "pickup_ts >= current_date - interval 1 day",
  options => map('target-file-size-bytes', '536870912')
);

-- 2. Tidy manifests
CALL demo.system.rewrite_manifests('nyc.taxis');

-- 3. Expire old snapshots
CALL demo.system.expire_snapshots(
  table       => 'nyc.taxis',
  older_than  => current_timestamp() - interval 7 days,
  retain_last => 10
);

-- 4. Garbage collect leftovers (only if you trust no writers from >3 days ago)
CALL demo.system.remove_orphan_files(
  table      => 'nyc.taxis',
  older_than => current_timestamp() - interval 3 days
);
```

## Table properties that help

```sql
ALTER TABLE demo.nyc.taxis SET TBLPROPERTIES (
  'history.expire.max-snapshot-age-ms' = '604800000',     -- 7 days
  'history.expire.min-snapshots-to-keep' = '10',
  'commit.manifest.target-size-bytes'  = '8388608',       -- 8 MB
  'write.parquet.row-group-size-bytes' = '8388608'
);
```

These are **defaults** the procedures use when you don't pass overrides. Set them once, fire the procedures with no args.

## Common pitfalls

- Running `remove_orphan_files` with no `older_than`. You can race in-flight writers and delete uncommitted files.
- Running `expire_snapshots` with a cutoff of "today". You destroy your recovery window.
- Never running maintenance at all. Storage grows, queries slow down, eventually you can't list the warehouse fast enough to plan.
- Running maintenance only manually, then forgetting for months.

## What's next

The catalog choice — REST, Hive, Glue, Nessie — and when each one fits.

→ [05-catalogs.md](05-catalogs.md)

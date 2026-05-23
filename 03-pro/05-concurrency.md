# 5. Concurrent writes and optimistic concurrency

## The one-sentence answer

Iceberg uses optimistic concurrency — each writer builds a new metadata file based on the current snapshot, and the catalog's compare-and-swap on the metadata pointer determines who wins; losers re-read and retry.

## The commit protocol

```
writer A                      catalog                  writer B
  │                              │                        │
  │ read current = vN            │                        │
  │ ─────────────────────────────►                        │
  │ ◄──── metadata.json (vN)     │                        │
  │                              │   read current = vN    │
  │                              │ ◄──────────────────────│
  │                              │ ─── metadata.json ────►│
  │ write data, manifest,        │                        │ write data, manifest,
  │  manifest list, vNN          │                        │  manifest list, vMM
  │                              │                        │
  │ CAS: vN → vNN                │                        │
  │ ────────────────────────────►│                        │
  │ ◄──── OK                     │                        │
  │                              │ CAS: vN → vMM (REJECT) │
  │                              │ ─── conflict ─────────►│
  │                              │   B re-reads current   │
  │                              │ ◄──────────────────────│
  │                              │ ─── now vNN ──────────►│
  │                              │ B re-checks, retries   │
  │                              │ ─── CAS vNN → vPP ────►│
  │                              │ ◄──── OK               │
```

The catalog's CAS is the only serialization point. Everything else — data files, manifests — runs in parallel.

## When retries succeed automatically

A retry usually succeeds when the two writers touched **different sets of data files**. Iceberg's commit-time check is:

- For appends: always safe to retry. New files don't conflict with new files.
- For updates/deletes: Iceberg checks whether the files you modified were also modified by the concurrent commit. If yes, conflict — the writer's transaction is **invalid** and needs to be re-evaluated against the new state.

The Spark Iceberg integration retries up to 4 times by default (`commit.retry.num-retries`).

## Tuning retry behavior

```sql
ALTER TABLE demo.nyc.taxis SET TBLPROPERTIES (
  'commit.retry.num-retries'        = '10',
  'commit.retry.min-wait-ms'        = '100',
  'commit.retry.max-wait-ms'        = '60000',
  'commit.retry.total-timeout-ms'   = '1800000'
);
```

For high-concurrency tables (streaming + batch writers on the same table), push retries higher. For low-concurrency tables, the defaults are fine.

## What can't be retried automatically

- **`DELETE FROM ... WHERE ...` losing a race with an `INSERT`.** The new rows may need deleting too — Iceberg can't know your intent. Spark errors out.
- **`MERGE INTO` losing a race with another `MERGE INTO`.** Both sides may have inserted the same key.
- **Schema-changing DDL** racing with a write that depended on the old schema.

In each case the loser sees an error like `CommitFailedException`. You handle it at the application layer — re-run the job against the new state.

## Streaming + batch on the same table

Common production pattern:

- A Spark Structured Streaming job appends micro-batches every 30s.
- A nightly batch job runs `MERGE INTO` for late-arriving CDC.
- A maintenance job runs compaction.

All three commit through the catalog. Strategies:

- **Stream commits are tiny and frequent.** Set `commit.retry.num-retries=20`.
- **Compact off-peak.** Maintenance contends with appends; do it when stream load is lowest, or partition the work.
- **Use branches for the batch.** Land the batch on `batch_in` branch, audit, fast-forward `main`. Streaming keeps writing to `main` unblocked.

## What "isolation" means here

Iceberg gives **snapshot isolation**: each read sees a single point-in-time snapshot for the whole query, no matter how long it runs or how many writes commit in the meantime. There are no dirty reads, no phantom reads.

For writes, Iceberg gives **serializable** semantics if you use COW with retries. With MOR equality deletes, the semantics depend on `write.merge.isolation-level`:

```sql
ALTER TABLE demo.nyc.taxis SET TBLPROPERTIES (
  'write.merge.isolation-level' = 'serializable'    -- default
);
-- alternative: 'snapshot' — faster, but two MERGEs can see each other's old state
```

## Detecting a hot-spot table

```sql
SELECT
  date_trunc('hour', committed_at) AS hr,
  COUNT(*)                          AS commits
FROM demo.nyc.taxis.snapshots
GROUP BY 1
ORDER BY 1 DESC
LIMIT 24;
```

If you see >100 commits/hour, you're a candidate for branch-based writes or batching.

## Common pitfalls

- Two streaming jobs writing to the same partitions of the same table. They'll spend most of their time retrying. Either partition by writer or use branches.
- Catching `CommitFailedException` and silently swallowing it. Your data isn't written; you just hid the bug.
- Setting `commit.retry.num-retries` to 1000. You hide a structural problem with backoff.
- Maintenance and writes contending; compaction always loses to busy streams. Use `where => "..."` to limit compaction scope.

## What's next

Putting it together for production: file sizes, manifest tuning, table properties.

→ [06-performance-tuning.md](06-performance-tuning.md)

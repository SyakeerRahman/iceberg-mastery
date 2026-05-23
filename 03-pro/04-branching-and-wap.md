# 4. Branching, tagging, and WAP

## The one-sentence answer

An Iceberg branch is a named, mutable snapshot pointer on a single table; a tag is the immutable version — together they let you write, audit, then publish (WAP) without touching `main` until you're sure.

## The shapes

```
main ──── snap-A ──── snap-B ──── snap-C  ◄── current
                          │
                          └── audit branch ──── snap-D  ◄── new data, not visible to main readers
```

`main` is itself a branch. Every table starts with `main`. A new branch is created **at a specific snapshot** and accumulates its own commits independently.

A tag is just a label glued to a snapshot ID — `release-2026-05-22`, `audit-pass`, `golden`. Tags don't move.

## Create and use them

```sql
-- branch off the current snapshot
ALTER TABLE demo.nyc.taxis CREATE BRANCH audit;

-- branch off a specific snapshot
ALTER TABLE demo.nyc.taxis CREATE BRANCH audit_old AS OF VERSION 4203808019283;

-- tag a snapshot
ALTER TABLE demo.nyc.taxis CREATE TAG `release-2026-05-22`;

-- list refs
SELECT * FROM demo.nyc.taxis.refs;

-- drop
ALTER TABLE demo.nyc.taxis DROP BRANCH audit;
ALTER TABLE demo.nyc.taxis DROP TAG `release-2026-05-22`;
```

## Read from a branch or tag

```sql
SELECT * FROM demo.nyc.taxis VERSION AS OF 'audit';
SELECT * FROM demo.nyc.taxis VERSION AS OF 'release-2026-05-22';
```

```python
spark.read.option("branch", "audit").table("demo.nyc.taxis")
spark.read.option("tag", "release-2026-05-22").table("demo.nyc.taxis")
```

## Write to a branch

Use the branch suffix on the table identifier:

```sql
INSERT INTO demo.nyc.taxis.branch_audit VALUES (...);
DELETE FROM demo.nyc.taxis.branch_audit WHERE pickup_zone IS NULL;
```

Or in DataFrame writes:

```python
df.writeTo("demo.nyc.taxis").option("branch", "audit").append()
```

`main` readers see nothing of these changes. The branch builds up its own snapshots.

## The WAP pattern

```
   1. WRITE                  2. AUDIT                  3. PUBLISH

   Today's batch lands       Run quality checks        Fast-forward main to audit
   on `audit` branch         against the branch        with one ALTER
                             SELECT … FROM
                             demo.nyc.taxis VERSION
                             AS OF 'audit'
```

In SQL:

```sql
-- 1. Write
INSERT INTO demo.nyc.taxis.branch_audit SELECT * FROM staging.today;

-- 2. Audit
SELECT COUNT(*) FROM demo.nyc.taxis.branch_audit WHERE fare < 0;
SELECT COUNT(*) FROM demo.nyc.taxis.branch_audit WHERE pickup_ts IS NULL;
-- + your dbt tests, Soda checks, Great Expectations, etc.

-- 3. Publish: fast-forward main
ALTER TABLE demo.nyc.taxis REPLACE BRANCH main AS OF VERSION (
  SELECT snapshot_id FROM demo.nyc.taxis.refs WHERE name = 'audit'
);

-- Optional: drop the audit branch
ALTER TABLE demo.nyc.taxis DROP BRANCH audit;
```

If audit fails, `main` is untouched. Drop the audit branch, fix the upstream, try again.

## Tag for release boundaries

Pin a snapshot you shipped from:

```sql
ALTER TABLE demo.nyc.taxis CREATE TAG `release-2026-05-22` RETAIN 90 DAYS;
```

`RETAIN 90 DAYS` keeps the tag (and its referenced data files) safe from `expire_snapshots` for 90 days. Without `RETAIN`, the tag is also subject to the table's snapshot retention.

Six months later, an auditor can ask "what did this table look like when we shipped release X?" and you point them at the tag.

## Branch retention

```sql
ALTER TABLE demo.nyc.taxis CREATE BRANCH staging
  RETAIN 7 DAYS
  WITH SNAPSHOT RETENTION 5 SNAPSHOTS;
```

Branches that aren't `main` can have their own retention rules — useful for ephemeral CI branches.

## Caveats

- Branches are **per table**. A "branch of all my tables" needs Nessie or similar.
- `REPLACE BRANCH main` is a fast-forward only if `main` is an ancestor of the target. If `main` moved on independently, you have to merge (rewriting commits) or rebase. Iceberg doesn't have built-in merge — you script it (re-apply the audit-branch changes onto current main).
- Writes to a branch from one engine and to `main` from another are independent. They can't conflict.

## Common pitfalls

- Forgetting to drop audit branches after publishing. Stale branches keep their snapshots from expiring; storage grows.
- Reading from a branch in production code by name without an explicit fallback. Branch gets dropped → query errors.
- Treating Iceberg branches like git branches with merge commits. They're more like CDC-style "alternate timelines". Plan accordingly.
- Setting `RETAIN` too low on a release tag and losing the data files on the next maintenance run.

## What's next

Concurrent writers — how Iceberg arbitrates competing commits and what to do when they retry forever.

→ [05-concurrency.md](05-concurrency.md)

# Tier 2 — Amateur

You'll learn how Iceberg actually performs in the real world: how partitioning works (and why it's nothing like Hive), how to evolve a partition spec without rewriting data, how to fix the small files problem with compaction, and how to keep storage from growing forever with the maintenance procedures. You'll come out able to reason about a slow query and identify whether it's a partitioning, compaction, or catalog problem.

## Prerequisites

- Beginner tier completed. You can create tables, write rows, time-travel, and read metadata tables.
- Comfortable predicting how many files an `INSERT` produces under a given spec.
- The stack still runs locally.

## Lessons

1. [Partitioning and hidden partitioning](01-partitioning.md)
2. [Partition evolution](02-partition-evolution.md)
3. [Compaction and the small files problem](03-compaction.md)
4. [Maintenance: expire, clean, repeat](04-maintenance.md)
5. [Catalogs: which one to pick](05-catalogs.md)

## Labs

1. [Partition evolution in action](hands-on/lab-01-partition-evolution.md)
2. [Compaction: small files in, big sorted files out](hands-on/lab-02-compaction.md)
3. [Full maintenance run](hands-on/lab-03-maintenance.md)

## Checkpoint

You're ready for **Tier 3 — Pro** when you can:

- Predict whether a `WHERE` clause will hit hidden-partition pruning, file-level min/max pruning, both, or neither.
- Convert a Hive-style "partition by year/month/day columns" instinct into one or two `days(...)` / `hours(...)` transforms.
- Evolve a partition spec live and explain how queries scan both old and new layout.
- Look at `.files` and decide whether compaction will help.
- Write a maintenance script that compacts, expires snapshots, and removes orphans — and explain why each step is needed and what could go wrong.
- Pick between REST, Glue, Nessie, and Hive Metastore based on a deployment context.

→ Continue to [Tier 3 — Pro](../03-pro/README.md).

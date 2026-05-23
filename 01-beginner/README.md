# Tier 1 — Beginner

You'll learn what Apache Iceberg is, how its three layers fit together, and how to create, write to, read from, and time-travel a real table running on Spark + REST catalog + MinIO. You'll come out able to reason about why "a table is just a metadata pointer" and why schema changes don't rewrite data.

## Prerequisites

- Comfortable with SQL: `CREATE TABLE`, `INSERT`, `SELECT ... GROUP BY`.
- Have run `docker compose up` for something before.
- A passing familiarity with Parquet or columnar storage. You don't need to be deep.
- The `sample-project/` stack works locally (`cd sample-project && docker compose up -d`).

## Lessons

1. [What is Apache Iceberg](01-what-is-iceberg.md)
2. [The three layers](02-three-layers.md)
3. [Snapshots and immutability](03-snapshots.md)
4. [Schema evolution](04-schema-evolution.md)
5. [Reading and writing with Spark](05-reading-and-writing.md)

## Labs

1. [Your first Iceberg table](hands-on/lab-01-first-table.md)
2. [Schema evolution without rewriting data](hands-on/lab-02-schema-evolution.md)
3. [Time travel and rollback](hands-on/lab-03-time-travel.md)

## Checkpoint

You're ready for **Tier 2 — Amateur** when you can:

- Draw the catalog → metadata → manifest list → manifest → data file diagram from memory.
- Explain why renaming a column doesn't rewrite Parquet files.
- Tell the difference between time travel (`VERSION AS OF`) and rollback (`rollback_to_snapshot`).
- Predict, before running an `INSERT`, how many new Parquet files it will produce given the partition spec.
- Recover a table after an accidental `DELETE` using snapshots.
- Read the `.snapshots`, `.history`, `.files`, and `.partitions` metadata tables and explain what each tells you.

→ Continue to [Tier 2 — Amateur](../02-amateur/README.md).

# Iceberg Mastery

From zero to running, querying, and tuning Apache Iceberg tables on a real lakehouse stack you can `docker compose up` on your laptop.

This module teaches Iceberg the way you'd actually use it: a REST catalog, MinIO as S3, Spark for writes and reads, and Python/SQL for everything else. By the end of the pro tier you can design partitioning, run maintenance, do MERGE INTO row-level updates, branch a table for WAP, and reason about metadata internals.

## The three tiers

| Tier | Who it's for | Time |
|---|---|---|
| **[01 — Beginner](01-beginner/README.md)** | First time seeing a table format. You know SQL and a little Spark. | ~4 hours |
| **[02 — Amateur](02-amateur/README.md)** | You've written rows and read them back. Now you care about partitions and file counts. | ~6 hours |
| **[03 — Pro](03-pro/README.md)** | You're putting Iceberg in production and need MERGE, branching, and maintenance to be muscle memory. | ~10 hours |

## Roadmap

```
   beginner               amateur                       pro
 ┌──────────┐          ┌──────────────┐           ┌──────────────────┐
 │ catalog  │          │ partitioning │           │ metadata layout  │
 │ snapshot │  ─────►  │ compaction   │  ─────►   │ MERGE / WAP      │
 │ schema   │          │ maintenance  │           │ tuning + CDC     │
 │ time     │          │ catalogs     │           │ concurrency      │
 │ travel   │          │              │           │ production ops   │
 └──────────┘          └──────────────┘           └──────────────────┘
       │                      │                            │
       ▼                      ▼                            ▼
  3 labs               3 labs                       3 labs

   all labs run against sample-project/  (docker compose up)
```

## How to use this module

1. `git clone` and open this folder.
2. `cd sample-project && docker compose up -d` — your lakehouse is ready in ~90 seconds.
3. Read [01-beginner/README.md](01-beginner/README.md) and do every lab.
4. Don't skip the **Break it on purpose** sections in the labs. They are the point.

## Reference

- **[cheatsheet.md](cheatsheet.md)** — commands grouped by intent.
- **[glossary.md](glossary.md)** — every Iceberg term in plain English.
- **[sample-project/](sample-project/)** — the Docker Compose stack the labs run against.

→ Start here: [01-beginner/README.md](01-beginner/README.md)

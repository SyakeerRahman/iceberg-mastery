# Lab 1 — Your first Iceberg table

**Goal:** Spin up the lakehouse stack, create a table, write rows, and watch the metadata + Parquet files appear in MinIO.

**Time:** ~25 min.

**You'll practice:** docker compose, Spark SQL, the three-layer file layout, metadata tables.

**Prereq:** Docker Desktop running. Read lessons 1–5.

---

## Step 1 — Bring up the stack

```bash
cd sample-project
docker compose up -d
docker compose ps
```

You should see four containers: `spark-iceberg`, `iceberg-rest`, `minio`, `mc`. First pull takes a couple minutes; subsequent boots take ~10 seconds.

Open the MinIO console at <http://localhost:9001> (user `admin`, password `password`). There should be an empty bucket called `warehouse`.

## Step 2 — Open a Spark SQL shell

```bash
docker compose exec spark-iceberg spark-sql
```

You're now at a `spark-sql>` prompt with the `demo` catalog wired up to the REST catalog server, which is wired up to MinIO. The full chain.

## Step 3 — Create your first table

```sql
CREATE NAMESPACE IF NOT EXISTS demo.nyc;

CREATE TABLE demo.nyc.taxis (
  vendor_id     BIGINT,
  trip_id       BIGINT,
  pickup_ts     TIMESTAMP,
  trip_distance DOUBLE,
  fare          DOUBLE,
  pickup_zone   STRING
)
USING iceberg
PARTITIONED BY (vendor_id);

SHOW TABLES IN demo.nyc;
```

Refresh the MinIO console. You should now see:

```
warehouse/
└── nyc/
    └── taxis/
        └── metadata/
            └── v1.metadata.json
```

**No data files yet** — the table exists but has no rows.

## Step 4 — Write some rows

```sql
INSERT INTO demo.nyc.taxis VALUES
  (1, 1000, TIMESTAMP '2026-05-22 09:00:00', 1.5, 12.5, 'JFK'),
  (1, 1001, TIMESTAMP '2026-05-22 09:01:00', 3.2, 18.0, 'Manhattan'),
  (2, 1002, TIMESTAMP '2026-05-22 09:02:00', 0.8, 7.25, 'Brooklyn'),
  (2, 1003, TIMESTAMP '2026-05-22 09:03:00', 11.4, 48.0, 'JFK'),
  (3, 1004, TIMESTAMP '2026-05-22 09:04:00', 2.1, 15.5, 'Queens');

SELECT COUNT(*) FROM demo.nyc.taxis;
```

Refresh MinIO again. Now you have:

```
warehouse/nyc/taxis/
├── data/
│   ├── vendor_id=1/00000-...parquet
│   ├── vendor_id=2/00000-...parquet
│   └── vendor_id=3/00000-...parquet
└── metadata/
    ├── v1.metadata.json
    ├── v2.metadata.json          ◄── new
    ├── snap-...avro              ◄── manifest list
    └── ...-m0.avro               ◄── manifest
```

Three data files because you partitioned by `vendor_id` and you inserted three distinct vendor values.

## Step 5 — Read it back

```sql
SELECT pickup_zone, COUNT(*) AS trips, SUM(fare) AS revenue
FROM demo.nyc.taxis
GROUP BY pickup_zone
ORDER BY revenue DESC;
```

## Step 6 — Look at the metadata

```sql
SELECT snapshot_id, committed_at, operation, summary['added-data-files'] AS files_added
FROM demo.nyc.taxis.snapshots;

SELECT file_path, record_count, file_size_in_bytes, partition
FROM demo.nyc.taxis.files;

SELECT * FROM demo.nyc.taxis.history;
```

The first query proves a snapshot exists. The second lists every data file with its row count and size. The third shows the lineage.

## Step 7 — Add more rows and watch a new snapshot appear

```sql
INSERT INTO demo.nyc.taxis VALUES
  (1, 2000, TIMESTAMP '2026-05-22 10:00:00', 5.5, 22.0, 'Bronx'),
  (2, 2001, TIMESTAMP '2026-05-22 10:01:00', 1.8, 11.0, 'Manhattan');

SELECT snapshot_id, committed_at, operation, summary['added-data-files'] AS files_added
FROM demo.nyc.taxis.snapshots;
```

You now have two snapshots. The second adds two data files.

## Break it on purpose

1. From the MinIO console, **delete one of the data files** under `warehouse/nyc/taxis/data/vendor_id=1/`.
2. Back at the Spark shell, run:
   ```sql
   SELECT COUNT(*) FROM demo.nyc.taxis;
   ```
   It will error with a `FileNotFoundException` or similar. The manifest still references a file that no longer exists. **Lesson: never touch the warehouse path by hand.**
3. Recover by rolling back to before the broken state:
   ```sql
   SELECT * FROM demo.nyc.taxis.snapshots ORDER BY committed_at;
   CALL demo.system.rollback_to_snapshot('nyc.taxis', <id-of-an-older-snapshot>);
   SELECT COUNT(*) FROM demo.nyc.taxis;
   ```
   Or rebuild from scratch with `./scripts/reset.sh`.

## Checkpoint

1. What does the catalog point to — a table name, a directory, or a metadata file?
2. After your second `INSERT`, how many `vNN.metadata.json` files are in MinIO and why?
3. Why are there exactly three Parquet data files after Step 4, and not five?
4. If you delete a data file by hand and the manifest still references it, what state is the table in and how do you recover?

→ Next: [lab-02-schema-evolution.md](lab-02-schema-evolution.md)

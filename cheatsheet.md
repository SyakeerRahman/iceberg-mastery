# Iceberg Cheatsheet

Commands grouped by intent. Assume Spark SQL with a catalog named `demo` configured for Iceberg, as in `sample-project/`.

---

## Spin up the lab

```bash
cd sample-project
docker compose up -d
docker compose exec spark-iceberg spark-sql
```

Open the MinIO console at <http://localhost:9001> (user `admin`, pass `password`).

## Create

```sql
CREATE TABLE demo.nyc.taxis (
  vendor_id   BIGINT,
  trip_id     BIGINT,
  trip_distance FLOAT,
  fare_amount   DOUBLE,
  store_and_fwd_flag STRING
)
USING iceberg
PARTITIONED BY (vendor_id);
```

```sql
CREATE TABLE demo.nyc.events (
  id        BIGINT,
  ts        TIMESTAMP,
  payload   STRING
)
USING iceberg
PARTITIONED BY (days(ts));      -- hidden partitioning
```

## Write

```sql
INSERT INTO demo.nyc.taxis VALUES (1, 1000, 1.5, 12.5, 'N');

INSERT OVERWRITE demo.nyc.taxis VALUES (1, 1000, 1.5, 12.5, 'N');

MERGE INTO demo.nyc.taxis t
USING staging s ON t.trip_id = s.trip_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *;
```

## Read

```sql
SELECT * FROM demo.nyc.taxis;

-- time travel by snapshot id
SELECT * FROM demo.nyc.taxis VERSION AS OF 4203808...;

-- time travel by timestamp
SELECT * FROM demo.nyc.taxis TIMESTAMP AS OF '2026-05-01 10:00:00';

-- branch / tag
SELECT * FROM demo.nyc.taxis VERSION AS OF 'audit-2026-q1';
```

## Inspect

```sql
SELECT * FROM demo.nyc.taxis.snapshots;
SELECT * FROM demo.nyc.taxis.history;
SELECT * FROM demo.nyc.taxis.files;
SELECT * FROM demo.nyc.taxis.manifests;
SELECT * FROM demo.nyc.taxis.partitions;
SELECT * FROM demo.nyc.taxis.refs;            -- branches and tags
```

## Schema evolution

```sql
ALTER TABLE demo.nyc.taxis ADD COLUMN pickup_zone STRING;
ALTER TABLE demo.nyc.taxis DROP COLUMN store_and_fwd_flag;
ALTER TABLE demo.nyc.taxis RENAME COLUMN fare_amount TO fare;
ALTER TABLE demo.nyc.taxis ALTER COLUMN trip_distance TYPE DOUBLE;
```

## Partition evolution

```sql
ALTER TABLE demo.nyc.events ADD PARTITION FIELD bucket(16, id);
ALTER TABLE demo.nyc.events DROP PARTITION FIELD days(ts);
ALTER TABLE demo.nyc.events REPLACE PARTITION FIELD days(ts) WITH hours(ts);
```

## Branching and tags (WAP)

```sql
ALTER TABLE demo.nyc.taxis CREATE BRANCH audit;
ALTER TABLE demo.nyc.taxis CREATE TAG `release-2026-05` AS OF VERSION 4203808...;

INSERT INTO demo.nyc.taxis.branch_audit VALUES (...);
SELECT * FROM demo.nyc.taxis.branch_audit;

ALTER TABLE demo.nyc.taxis REPLACE BRANCH main AS OF VERSION 4203808...;  -- fast-forward
```

## Maintenance

```sql
-- compact small files
CALL demo.system.rewrite_data_files('nyc.taxis');

-- compact and target file size
CALL demo.system.rewrite_data_files(
  table => 'nyc.taxis',
  options => map('target-file-size-bytes', '536870912')
);

-- consolidate manifests
CALL demo.system.rewrite_manifests('nyc.taxis');

-- expire snapshots older than 7 days
CALL demo.system.expire_snapshots('nyc.taxis', TIMESTAMP '2026-05-16 00:00:00');

-- delete orphan files (S3 cleanup)
CALL demo.system.remove_orphan_files(table => 'nyc.taxis', dry_run => true);
```

## Catalog admin

```sql
SHOW NAMESPACES IN demo;
CREATE NAMESPACE demo.nyc;
DROP NAMESPACE demo.nyc CASCADE;

SHOW TABLES IN demo.nyc;
DROP TABLE demo.nyc.taxis PURGE;        -- PURGE deletes data files too
```

## Recovery

```sql
-- roll back to a snapshot
CALL demo.system.rollback_to_snapshot('nyc.taxis', 4203808...);

-- roll back to a timestamp
CALL demo.system.rollback_to_timestamp('nyc.taxis', TIMESTAMP '2026-05-22 09:00:00');

-- set current snapshot (forward or backward)
CALL demo.system.set_current_snapshot('nyc.taxis', 4203808...);
```

## PyIceberg one-liners

```python
from pyiceberg.catalog import load_catalog

cat = load_catalog("demo", **{
    "uri": "http://localhost:8181",
    "s3.endpoint": "http://localhost:9000",
})

tbl = cat.load_table("nyc.taxis")
df  = tbl.scan().to_pandas()
tbl.append(arrow_table)
tbl.history()
```

## Common Spark configs (for `spark-defaults.conf`)

```
spark.sql.extensions                              org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions
spark.sql.catalog.demo                            org.apache.iceberg.spark.SparkCatalog
spark.sql.catalog.demo.type                       rest
spark.sql.catalog.demo.uri                        http://iceberg-rest:8181
spark.sql.catalog.demo.io-impl                    org.apache.iceberg.aws.s3.S3FileIO
spark.sql.catalog.demo.warehouse                  s3://warehouse/
spark.sql.catalog.demo.s3.endpoint                http://minio:9000
spark.sql.defaultCatalog                          demo
```

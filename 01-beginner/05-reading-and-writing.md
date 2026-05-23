# 5. Reading and writing with Spark

## The one-sentence answer

Once Spark knows your catalog, an Iceberg table is just `catalog.namespace.table` — every read and write is normal Spark SQL or DataFrame code.

## Wire Spark to the catalog

`sample-project/spark-defaults.conf` already does this — for reference, the four lines that matter:

```
spark.sql.extensions          org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions
spark.sql.catalog.demo        org.apache.iceberg.spark.SparkCatalog
spark.sql.catalog.demo.type   rest
spark.sql.catalog.demo.uri    http://iceberg-rest:8181
```

The first line enables Iceberg's extra SQL (`MERGE`, `CALL`, branches, tags). The other three register a catalog named `demo` backed by the REST server.

## Create a table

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
```

`USING iceberg` is the magic word. Without it Spark creates a plain Hive table.

## Write

```sql
INSERT INTO demo.nyc.taxis VALUES
  (1, 1000, TIMESTAMP '2026-05-22 09:00:00', 1.5, 12.5, 'JFK'),
  (2, 1001, TIMESTAMP '2026-05-22 09:01:00', 3.2, 18.0, 'Manhattan');
```

From a DataFrame:

```python
df.writeTo("demo.nyc.taxis").append()
df.writeTo("demo.nyc.taxis").overwritePartitions()   # replace only touched partitions
df.writeTo("demo.nyc.taxis").createOrReplace()        # blow it away and rewrite
```

`writeTo` is the v2 API — use it. The old `df.write.format("iceberg")` still works but is being retired.

## Read

```sql
SELECT vendor_id, COUNT(*), SUM(fare)
FROM demo.nyc.taxis
WHERE pickup_ts >= TIMESTAMP '2026-05-22 09:00:00'
GROUP BY vendor_id;
```

```python
df = spark.table("demo.nyc.taxis")
df.filter("pickup_zone = 'JFK'").show()
```

Identical to any other Spark table.

## Update and delete

```sql
UPDATE demo.nyc.taxis SET fare = fare + 1.0 WHERE pickup_zone = 'JFK';
DELETE FROM demo.nyc.taxis WHERE trip_id = 1000;
```

These work because Iceberg's Spark extensions implement them. On a plain Hive table, they don't.

## Upsert

```sql
MERGE INTO demo.nyc.taxis t
USING staging s ON t.trip_id = s.trip_id
WHEN MATCHED THEN UPDATE SET t.fare = s.fare, t.pickup_zone = s.pickup_zone
WHEN NOT MATCHED THEN INSERT *;
```

`MERGE INTO` is the workhorse for change-data-capture loads. Pro tier covers it in depth.

## Look around inside the table

```sql
SELECT * FROM demo.nyc.taxis.snapshots;
SELECT * FROM demo.nyc.taxis.history;
SELECT * FROM demo.nyc.taxis.files;
SELECT * FROM demo.nyc.taxis.partitions;
```

These are **metadata tables** — read-only views into the table's own bookkeeping. Free, fast, no scan of the data files.

## Time travel from a query

```sql
SELECT COUNT(*) FROM demo.nyc.taxis VERSION AS OF 4203808019283;
SELECT COUNT(*) FROM demo.nyc.taxis TIMESTAMP AS OF '2026-05-22 09:00:00';
```

```python
spark.read.option("snapshot-id", "4203808019283").table("demo.nyc.taxis").count()
spark.read.option("as-of-timestamp", "1747900800000").table("demo.nyc.taxis").count()
```

## Common pitfalls

- Forgetting `USING iceberg`. Spark creates a Hive table; nothing works as expected.
- Trying `MERGE INTO` without the extensions line. Errors as "syntax not supported".
- Pointing `as-of-timestamp` at milliseconds when Iceberg expects an ISO string in SQL — use one or the other, not both.
- Writing from two parallel Spark jobs to the same table without retries — concurrent commits will sometimes fail. Wrap the write in retry logic for streaming-style workloads.

## What's next

Stop reading, start running. Lab 1 spins up the stack, creates your first table, and proves it works.

→ [hands-on/lab-01-first-table.md](hands-on/lab-01-first-table.md)

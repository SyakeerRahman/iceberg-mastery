# 5. Catalogs: which one to pick

## The one-sentence answer

The catalog is just a CAS pointer from `namespace.table` to the current metadata file — Iceberg supports several backends and the choice is about *who else needs to read your tables* and *what you already run in production*.

## The contract

A catalog has to do four things, atomically and durably:

1. Resolve `namespace.table` → current metadata file path.
2. Compare-and-swap that pointer on commit.
3. Create/drop namespaces and tables.
4. List tables and namespaces.

That's it. Storage is separate; the catalog stores only metadata pointers.

## The backends

| Catalog | Strength | Weakness | Pick when |
|---|---|---|---|
| **REST** | Simple HTTP, federates across engines, no vendor lock | You run the server (or pay someone) | Greenfield, multi-engine, modern stack |
| **Hive Metastore** | Universal: every engine speaks it | Mutable in-place, no branching, MySQL ops | You already run HMS for a Hadoop estate |
| **AWS Glue** | Zero infra on AWS, native Athena/Redshift/EMR | AWS-locked, no branching, IAM dance | All-in AWS, want managed |
| **Nessie** | Git-style branches across **multiple tables** | One more service to run, less mainstream | You need cross-table transactions or audit branches |
| **JDBC** | Just a database table | Has to be PostgreSQL/MySQL/etc. you run | Tiny ops surface, single team |
| **Hadoop** | No external service — pointer is a file in the warehouse | No multi-writer safety, deprecated | Don't, in 2026 |

## REST catalog (what this module uses)

```
spark.sql.catalog.demo            org.apache.iceberg.spark.SparkCatalog
spark.sql.catalog.demo.type       rest
spark.sql.catalog.demo.uri        http://iceberg-rest:8181
spark.sql.catalog.demo.warehouse  s3://warehouse/
```

The REST catalog is just a spec. The reference implementation is `tabulario/iceberg-rest` — what's in `sample-project/`. In production you'd run something like Polaris, Lakekeeper, or the Tabular hosted version (now Databricks).

Multiple engines (Spark, Trino, Flink) all point at the same REST URL and see the same tables. That's the killer feature versus per-engine catalogs.

## AWS Glue

```
spark.sql.catalog.demo            org.apache.iceberg.spark.SparkCatalog
spark.sql.catalog.demo.catalog-impl  org.apache.iceberg.aws.glue.GlueCatalog
spark.sql.catalog.demo.warehouse  s3://my-warehouse/
spark.sql.catalog.demo.io-impl    org.apache.iceberg.aws.s3.S3FileIO
```

Athena, Redshift Spectrum, EMR, and Glue ETL all read the same Iceberg tables via Glue. If you're on AWS and your data lives in S3, this is the path of least resistance.

## Nessie

```
spark.sql.catalog.demo            org.apache.iceberg.spark.SparkCatalog
spark.sql.catalog.demo.catalog-impl  org.apache.iceberg.nessie.NessieCatalog
spark.sql.catalog.demo.uri        http://nessie:19120/api/v1
spark.sql.catalog.demo.ref        main
spark.sql.catalog.demo.warehouse  s3://warehouse/
```

Nessie gives you `git`-like branches that span **multiple tables**. Iceberg's own branches are per-table; Nessie's are catalog-wide. Useful when a "change" is "add to table A *and* update table B atomically" — Nessie lets you do both on a branch and merge as one.

## Hive Metastore

```
spark.sql.catalog.demo            org.apache.iceberg.spark.SparkCatalog
spark.sql.catalog.demo.type       hive
spark.sql.catalog.demo.uri        thrift://hms:9083
spark.sql.catalog.demo.warehouse  s3://warehouse/
```

Works. Boring. Pick this only if you already operate HMS and other tools (Presto, old Spark) need it.

## Switching catalogs without losing data

Iceberg metadata files are **self-describing**. You can register an existing Iceberg table under a different catalog by pointing the catalog at its current `metadata.json`:

```sql
CALL system.register_table(
  'demo.nyc.taxis',
  's3://warehouse/nyc/taxis/metadata/v37.metadata.json'
);
```

The data and history come along. The new catalog just starts pointing at the same metadata file. This is why "the catalog is just a pointer" matters.

## Common pitfalls

- Picking Hadoop catalog "because it's simple". It has no concurrency safety. Don't.
- Mixing two catalogs that both write to the same warehouse. They will fight; one will silently lose.
- Forgetting to set `io-impl` to `S3FileIO` when on S3. The Hadoop S3A connector works but is slower.
- Trying to use Glue cross-region. Glue is regional.

## What's next

Three labs that actually exercise this stuff — partition evolution, compaction, and a full maintenance run.

→ [hands-on/lab-01-partition-evolution.md](hands-on/lab-01-partition-evolution.md)

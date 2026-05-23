# Iceberg Glossary

Every term you'll meet in this module, defined in plain English.

---

**Apache Iceberg.** An open table format for huge analytic datasets sitting on object storage. It turns a pile of Parquet files into something that behaves like a database table: schemas, snapshots, ACID writes, time travel.

**Table format.** A spec for the metadata files that sit on top of your data files (Parquet, ORC, Avro). Iceberg, Delta Lake, and Hudi are the three big ones. Without one, your data is just files; with one, it's a table.

**File format.** Parquet, ORC, Avro — the format of each individual data file. Iceberg uses Parquet by default. Table format and file format are different concerns.

**Data file.** A single Parquet (or ORC/Avro) file containing rows. Iceberg never modifies a data file once written — to change rows, it writes a new file and updates metadata to point at it.

**Manifest file.** An Avro file listing data files and their stats (min/max per column, row counts, null counts). Used to skip data files during query planning.

**Manifest list.** An Avro file listing manifest files for one snapshot. The top of the metadata pyramid for a snapshot.

**Metadata file (`v*.metadata.json`).** The JSON file that describes the table: schema history, partition spec history, snapshot list, current snapshot pointer.

**Snapshot.** A point-in-time view of the table — a manifest list plus the schema/spec it was written with. Every commit creates a new snapshot. Old snapshots stay around (and enable time travel) until you expire them.

**Catalog.** The thing that maps `namespace.table_name` to the current metadata file location. REST, Hive Metastore, AWS Glue, Nessie, JDBC, and Hadoop are all catalog backends. The catalog is the only mutable part of an Iceberg table.

**REST catalog.** A simple HTTP API for catalog operations. Replaces older catalogs (Hive, Hadoop) for new projects. This module uses the `tabulario/iceberg-rest` image.

**Namespace.** Iceberg's word for a database/schema. A grouping of tables, e.g., `nyc.taxis` — namespace is `nyc`, table is `taxis`.

**Warehouse.** The object-storage root where Iceberg writes all data and metadata for a catalog, e.g., `s3://warehouse/`.

**Schema evolution.** Adding, dropping, renaming, or retyping columns without rewriting data. Iceberg tracks columns by a stable internal ID, not by name or position, which is why it works.

**Partition spec.** The rules for how rows map to partitions. E.g., `PARTITIONED BY (days(ts))` means each day's rows go to their own partition.

**Hidden partitioning.** The user queries `WHERE ts BETWEEN ... AND ...` and Iceberg figures out which `days(ts)` partitions to read. Hive made you write `WHERE day = '2026-05-22'` by hand; Iceberg doesn't.

**Partition evolution.** Changing the partition spec (e.g., from daily to hourly) without rewriting old data. Old data keeps its old spec; new data uses the new one. Iceberg's planning handles both.

**Bucket partition transform.** `bucket(N, col)` — hashes `col` into `N` buckets. Use for high-cardinality columns (user IDs) where date-based partitions don't help.

**Sort order.** Optional in-file row ordering, e.g., sort by `event_time` so range queries skip more files. Set with `ALTER TABLE ... WRITE ORDERED BY`.

**Compaction (`rewrite_data_files`).** The maintenance procedure that takes many small files and rewrites them into fewer big ones. Critical for streaming or many-small-writes workloads.

**Manifest rewriting (`rewrite_manifests`).** Consolidates many small manifest files into fewer big ones. Speeds up query planning.

**Expire snapshots.** Deletes snapshot metadata (and any data files they uniquely referenced) older than a cutoff. Without this, your table grows forever.

**Orphan files.** Data files in the warehouse that no snapshot points to — usually leftovers from failed writes. `remove_orphan_files` cleans them.

**Copy-on-write (CoW).** Default mode for row-level updates: rewrite the whole affected data file. Read-cheap, write-expensive.

**Merge-on-read (MoR).** Updates are written as separate delete files; readers merge them at query time. Write-cheap, read-expensive. Reconciled by compaction.

**Delete file.** Either a *position delete* ("row 42 of file X is deleted") or an *equality delete* ("any row where id=7 is deleted"). Used in MoR.

**MERGE INTO.** The SQL command for upserts. Iceberg supports it on either CoW or MoR.

**Branch.** A named, independent line of commits on a table. Lets you write data, run validations, and only then merge into `main`. The WAP pattern.

**Tag.** A named, immutable pointer to a specific snapshot. Use for audits, releases, "this is what we shipped on 2026-05-01".

**WAP (Write-Audit-Publish).** Write data to a branch → run quality checks → fast-forward `main` to that branch. Iceberg branches make this a single ALTER statement.

**Optimistic concurrency.** Iceberg's commit model: each writer prepares a new metadata file based on the current one; on commit, if the catalog has moved on, retry. No locks.

**Time travel.** Reading the table as of an older snapshot ID or timestamp. `SELECT ... FROM t VERSION AS OF <id>`.

**Rollback.** Setting the current snapshot pointer to an older snapshot. Time travel that sticks.

**S3FileIO.** Iceberg's S3 client implementation. Faster than the Hadoop S3A connector and what you want with MinIO.

**Spark Iceberg extensions.** `IcebergSparkSessionExtensions` — the Spark plugin that enables Iceberg-specific SQL like `MERGE INTO`, `CALL`, branch/tag DDL.

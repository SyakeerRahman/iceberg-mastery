"""Seed the demo.nyc.taxis table with a small but realistic dataset.

Run inside the spark-iceberg container:
    docker compose exec spark-iceberg python /home/iceberg/scripts/seed_taxis.py
"""
from datetime import datetime, timedelta
from random import Random

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    DoubleType,
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

ROWS = 50_000
SEED = 42


def build_rows(n: int):
    r = Random(SEED)
    start = datetime(2026, 1, 1)
    vendors = [1, 2, 3]
    zones = ["JFK", "LGA", "EWR", "Manhattan", "Brooklyn", "Queens", "Bronx"]
    for i in range(n):
        ts = start + timedelta(seconds=r.randint(0, 60 * 60 * 24 * 120))
        vendor = r.choice(vendors)
        distance = round(r.uniform(0.3, 25.0), 2)
        fare = round(2.5 + distance * r.uniform(2.4, 3.1), 2)
        zone = r.choice(zones)
        yield (vendor, 10_000_000 + i, ts, distance, fare, zone)


def main() -> None:
    spark = SparkSession.builder.appName("seed-taxis").getOrCreate()

    spark.sql("CREATE NAMESPACE IF NOT EXISTS demo.nyc")
    spark.sql("DROP TABLE IF EXISTS demo.nyc.taxis PURGE")
    spark.sql(
        """
        CREATE TABLE demo.nyc.taxis (
            vendor_id     BIGINT,
            trip_id       BIGINT,
            pickup_ts     TIMESTAMP,
            trip_distance DOUBLE,
            fare          DOUBLE,
            pickup_zone   STRING
        )
        USING iceberg
        PARTITIONED BY (vendor_id, days(pickup_ts))
        TBLPROPERTIES (
            'write.target-file-size-bytes' = '134217728',
            'write.parquet.compression-codec' = 'zstd'
        )
        """
    )

    schema = StructType(
        [
            StructField("vendor_id", LongType(), False),
            StructField("trip_id", LongType(), False),
            StructField("pickup_ts", TimestampType(), False),
            StructField("trip_distance", DoubleType(), False),
            StructField("fare", DoubleType(), False),
            StructField("pickup_zone", StringType(), False),
        ]
    )

    df = spark.createDataFrame(list(build_rows(ROWS)), schema=schema)
    df.writeTo("demo.nyc.taxis").append()

    count = spark.sql("SELECT COUNT(*) AS n FROM demo.nyc.taxis").collect()[0]["n"]
    snap = spark.sql("SELECT snapshot_id FROM demo.nyc.taxis.snapshots ORDER BY committed_at DESC LIMIT 1").collect()[0]["snapshot_id"]
    print(f"seeded {count} rows; current snapshot = {snap}")

    spark.stop()


if __name__ == "__main__":
    main()

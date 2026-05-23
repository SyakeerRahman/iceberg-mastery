# Sample Project — Lakehouse in a box

A four-container Docker Compose stack that gives you a real Iceberg setup on `localhost`:

```
┌────────────────┐    ┌───────────────────┐    ┌─────────────────┐
│ spark-iceberg  │───▶│ iceberg-rest      │───▶│ minio (S3)      │
│ Spark 3.5 +    │    │ REST catalog      │    │ warehouse bucket│
│ Iceberg 1.5    │    │ on :8181          │    │ :9000  :9001 UI │
└────────────────┘    └───────────────────┘    └─────────────────┘
       ▲                                                │
       └────────── reads/writes Parquet ────────────────┘
```

## Quickstart

```bash
docker compose up -d

# wait ~60 seconds the first time (image pulls)
docker compose ps
```

You should see four containers running: `spark-iceberg`, `iceberg-rest`, `minio`, `mc`.

Open the MinIO console at <http://localhost:9001> — user `admin`, password `password`. You should see an empty bucket called `warehouse`.

Open Jupyter at <http://localhost:8888> (no token).

## Talk to Spark

```bash
docker compose exec spark-iceberg spark-sql
```

You're now in a Spark SQL shell with the `demo` catalog wired up:

```sql
CREATE NAMESPACE IF NOT EXISTS demo.nyc;

CREATE TABLE demo.nyc.taxis (
  vendor_id BIGINT,
  trip_id   BIGINT,
  fare      DOUBLE
) USING iceberg;

INSERT INTO demo.nyc.taxis VALUES (1, 1000, 12.5), (2, 1001, 7.25);
SELECT * FROM demo.nyc.taxis;
```

Refresh the MinIO console — you'll see `warehouse/nyc/taxis/metadata/` and `warehouse/nyc/taxis/data/`.

## Layout

```
sample-project/
├── docker-compose.yaml         # the stack
├── spark-defaults.conf         # Spark → REST catalog → MinIO wiring
├── scripts/
│   ├── seed_taxis.py           # writes the demo taxi dataset
│   └── reset.sh                # nukes and recreates everything
├── notebooks/
│   └── 00-smoke-test.ipynb     # a one-cell sanity check
├── tests/
│   ├── test_smoke.py           # asserts the stack is reachable
│   └── test_seed.py            # asserts seed wrote rows
└── .github/workflows/ci.yml    # boots the stack in CI and runs the tests
```

## Resetting

```bash
./scripts/reset.sh
```

This stops containers, deletes the MinIO data volume, and brings everything back up clean.

## Troubleshooting

- **`spark-iceberg` keeps restarting.** First pull is ~2 GB; give it a couple of minutes. `docker compose logs spark-iceberg` to watch.
- **`Connection refused` from Spark to REST.** `iceberg-rest` takes ~10 seconds to start. Just retry the command.
- **`NoSuchBucket: warehouse`.** The `mc` init container failed. Check `docker compose logs mc`, then `docker compose restart mc`.
- **Port 9000 already in use.** Something else is using it (often another MinIO or Portainer). Stop it or remap in `docker-compose.yaml`.
- **Windows file paths.** The compose file uses Unix-style mounts; Docker Desktop on Windows handles the translation. Don't `cd` into `sample-project` from inside WSL and Windows at the same time — pick one.

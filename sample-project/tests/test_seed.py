"""Run the seed script inside the container, then assert it produced rows.

Usage:
    pytest tests/test_seed.py
"""
import json
import subprocess

import requests


def docker_exec(*args: str) -> str:
    out = subprocess.check_output(
        ["docker", "compose", "exec", "-T", "spark-iceberg", *args],
        text=True,
    )
    return out


def test_seed_script_writes_rows():
    docker_exec("python", "/home/iceberg/scripts/seed_taxis.py")

    sql = "SELECT COUNT(*) AS n FROM demo.nyc.taxis"
    out = docker_exec("spark-sql", "-S", "-e", sql)
    last_line = [line for line in out.strip().splitlines() if line.strip()][-1]
    assert int(last_line.split("\t")[0]) > 0


def test_seed_creates_snapshot():
    r = requests.get("http://localhost:8181/v1/namespaces/nyc/tables/taxis", timeout=5)
    assert r.status_code == 200
    meta_location = r.json()["metadata-location"]
    assert meta_location.startswith("s3://warehouse/nyc/taxis/metadata/")

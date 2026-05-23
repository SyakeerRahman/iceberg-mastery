"""Stack-level smoke tests. Run from the host with the stack up.

Usage:
    pip install requests pytest
    pytest tests/test_smoke.py
"""
import os

import pytest
import requests

REST_URL = os.environ.get("ICEBERG_REST_URL", "http://localhost:8181")
MINIO_URL = os.environ.get("MINIO_URL", "http://localhost:9000")


def test_rest_catalog_is_up():
    r = requests.get(f"{REST_URL}/v1/config", timeout=5)
    assert r.status_code == 200
    body = r.json()
    assert "defaults" in body or "overrides" in body


def test_minio_is_up():
    r = requests.get(f"{MINIO_URL}/minio/health/ready", timeout=5)
    assert r.status_code == 200


@pytest.mark.parametrize("ns", ["demo"])
def test_can_list_namespaces(ns):
    r = requests.get(f"{REST_URL}/v1/namespaces", timeout=5)
    assert r.status_code == 200
    assert "namespaces" in r.json()

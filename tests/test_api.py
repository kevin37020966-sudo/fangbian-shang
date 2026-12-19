from __future__ import annotations

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_health() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_index_page() -> None:
    resp = client.get("/")
    assert resp.status_code == 200
    assert "方便上" in resp.text


def test_list_toilets() -> None:
    resp = client.get("/api/toilets?lat=22.631386&lng=120.301951")
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] > 0
    assert body["items"][0]["distance_m"] <= body["items"][-1]["distance_m"]

import pytest

pytestmark = pytest.mark.asyncio

async def test_health_endpoint(app_client):
    response = await app_client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

async def test_get_telemetry_empty(app_client):
    response = await app_client.get("/telemetry")
    assert response.status_code == 200
    assert response.json() == []

async def test_get_anomalies_empty(app_client):
    response = await app_client.get("/anomalies")
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 0
    assert data["anomalies"] == []

async def test_get_stats(app_client):
    response = await app_client.get("/alerts/stats")
    assert response.status_code == 200
    data = response.json()
    assert data["total_readings"] == 0
    assert data["total_anomalies"] == 0

async def test_acknowledge_nonexistent(app_client):
    response = await app_client.post("/alerts/acknowledge", json={"anomaly_id": "nonexistent"})
    assert response.status_code == 404

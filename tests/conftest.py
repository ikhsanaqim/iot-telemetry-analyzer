import pytest
import os
import aiosqlite
from datetime import datetime, timezone
from httpx import ASGITransport, AsyncClient

from src.ingestion.parser import TelemetryReading, AnomalyRecord
from src.storage.timeseries import AsyncTimeSeriesStore
from src.api.main import app, get_store

@pytest.fixture
def sample_reading() -> TelemetryReading:
    return TelemetryReading(
        device_id="SEN-001",
        timestamp=datetime.now(timezone.utc),
        sensor_type="temperature",
        value=25.0,
        unit="°C",
        latitude=-4.0,
        longitude=114.0,
        metadata={"firmware": "1.0.0"}
    )

@pytest.fixture
def sample_anomaly(sample_reading) -> AnomalyRecord:
    return AnomalyRecord(
        reading=sample_reading,
        z_score=5.5,
        rolling_mean=20.0,
        rolling_std=0.9,
        severity="high",
        llm_explanation="A simulated anomaly for testing.",
        acknowledged=False
    )

@pytest.fixture
async def async_store(tmp_path):
    db_path = tmp_path / "test_telemetry.db"
    store = AsyncTimeSeriesStore(str(db_path))
    await store.connect()
    yield store
    await store.close()

@pytest.fixture
async def app_client(async_store):
    app.dependency_overrides[get_store] = lambda: async_store
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()

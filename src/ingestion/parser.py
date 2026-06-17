"""
Pydantic models for internal telemetry data flow.
These are used from simulation through storage — NOT for API responses.
"""
from datetime import datetime, timezone
from typing import Literal, Optional
from pydantic import BaseModel, Field, ValidationError
import uuid
import json
import logging

logger = logging.getLogger(__name__)


class TelemetryReading(BaseModel):
    """A single sensor reading from an IoT device."""
    reading_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    device_id: str                          # e.g. "SEN-001"
    timestamp: datetime                     # UTC, ISO 8601
    sensor_type: Literal[
        "temperature",
        "pressure",
        "humidity",
        "signal_strength",
    ]
    value: float                            # sensor reading value
    unit: str                               # e.g. "°C", "hPa", "%", "dBm"
    latitude: Optional[float] = None        # decimal degrees
    longitude: Optional[float] = None       # decimal degrees
    metadata: dict = Field(default_factory=dict)  # e.g. {"firmware": "2.1.0"}


class AnomalyRecord(BaseModel):
    """An anomaly detected by the statistical detector, optionally enriched by LLM."""
    anomaly_id: str = Field(default_factory=lambda: f"ANO-{uuid.uuid4().hex[:12]}")
    reading: TelemetryReading               # the reading that triggered anomaly
    z_score: float                          # computed z-score
    rolling_mean: float                     # mean of the rolling window at detection time
    rolling_std: float                      # std of the rolling window at detection time
    severity: Literal["low", "medium", "high", "critical"]
    llm_explanation: Optional[str] = None   # filled by explainer.py
    acknowledged: bool = False
    detected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def parse_telemetry(raw_json: str) -> TelemetryReading | None:
    """
    Parse raw JSON string into a TelemetryReading.
    Returns None if validation fails (logs warning, does not raise).
    """
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as e:
        logger.warning(f"Failed to parse JSON: {e}")
        return None

    try:
        return TelemetryReading.model_validate(data)
    except ValidationError as e:
        logger.warning(f"Telemetry validation failed: {e}")
        return None

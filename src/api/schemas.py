"""
Pydantic models for API request/response serialization.
"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class TelemetryResponse(BaseModel):
    reading_id: str
    device_id: str
    timestamp: datetime
    sensor_type: str
    value: float
    unit: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    metadata: dict = {}


class ThresholdInfo(BaseModel):
    mean: float
    std: float
    z_score: float


class AnomalyResponse(BaseModel):
    anomaly_id: str
    device_id: str
    sensor_type: str
    detected_at: datetime
    reading_timestamp: datetime
    value: float
    unit: str
    threshold: ThresholdInfo
    severity: str
    llm_explanation: Optional[str] = None
    acknowledged: bool


class AnomalyListResponse(BaseModel):
    count: int
    anomalies: list[AnomalyResponse]


class AcknowledgeRequest(BaseModel):
    anomaly_id: str


class AcknowledgeResponse(BaseModel):
    success: bool
    message: str


class StatsResponse(BaseModel):
    total_readings: int
    total_anomalies: int
    anomalies_by_severity: dict[str, int]
    unacknowledged_count: int
    latest_reading_time: Optional[datetime] = None


class HealthResponse(BaseModel):
    status: str
    timestamp: datetime

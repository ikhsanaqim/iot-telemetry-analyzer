"""
Anomaly endpoints.
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from src.storage.timeseries import AsyncTimeSeriesStore
from src.api.schemas import AnomalyListResponse, AnomalyResponse, ThresholdInfo

router = APIRouter()

async def get_store(request: Request) -> AsyncTimeSeriesStore:
    return request.app.state.store

def row_to_anomaly_response(row: dict) -> AnomalyResponse:
    return AnomalyResponse(
        anomaly_id=row["anomaly_id"],
        device_id=row["device_id"],
        sensor_type=row["sensor_type"],
        detected_at=row["detected_at"],
        reading_timestamp=row["reading_timestamp"],
        value=row["value"],
        unit=row["unit"],
        threshold=ThresholdInfo(
            mean=row["rolling_mean"],
            std=row["rolling_std"],
            z_score=row["z_score"]
        ),
        severity=row["severity"],
        llm_explanation=row["llm_explanation"],
        acknowledged=bool(row["acknowledged"])
    )

@router.get("", response_model=AnomalyListResponse)
async def list_anomalies(severity: Optional[str] = None, limit: int = 20, offset: int = 0, store: AsyncTimeSeriesStore = Depends(get_store)):
    rows = await store.get_anomalies(severity=severity, limit=limit, offset=offset)
    anomalies = [row_to_anomaly_response(row) for row in rows]
    return AnomalyListResponse(count=len(anomalies), anomalies=anomalies)

@router.get("/{anomaly_id}", response_model=AnomalyResponse)
async def get_anomaly(anomaly_id: str, store: AsyncTimeSeriesStore = Depends(get_store)):
    row = await store.get_anomaly_by_id(anomaly_id)
    if not row:
        raise HTTPException(status_code=404, detail="Anomaly not found")
    return row_to_anomaly_response(row)

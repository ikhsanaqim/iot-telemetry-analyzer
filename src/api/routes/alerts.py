"""
Alert management endpoints.
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from src.storage.timeseries import AsyncTimeSeriesStore
from src.api.schemas import AnomalyListResponse, AcknowledgeRequest, AcknowledgeResponse, StatsResponse
from src.api.routes.anomalies import row_to_anomaly_response

router = APIRouter()

async def get_store(request: Request) -> AsyncTimeSeriesStore:
    return request.app.state.store

@router.get("", response_model=AnomalyListResponse)
async def get_alerts(limit: int = 20, store: AsyncTimeSeriesStore = Depends(get_store)):
    # Get anomalies and filter unacknowledged. Using alternative implementation 
    # as described in plan but via custom query in the route to avoid adding 
    # to AsyncTimeSeriesStore unnecessarily.
    query = """
    SELECT a.*, r.device_id, r.sensor_type, r.value, r.unit,
           r.latitude, r.longitude, r.timestamp as reading_timestamp
    FROM anomalies a
    JOIN readings r ON a.reading_id = r.reading_id
    WHERE a.acknowledged = 0
    ORDER BY a.detected_at DESC LIMIT ?
    """
    async with store._db.execute(query, (limit,)) as cursor:
        rows = [dict(row) for row in await cursor.fetchall()]

    anomalies = [row_to_anomaly_response(row) for row in rows]
    return AnomalyListResponse(count=len(anomalies), anomalies=anomalies)

@router.post("/acknowledge", response_model=AcknowledgeResponse)
async def acknowledge_alert(request: AcknowledgeRequest, store: AsyncTimeSeriesStore = Depends(get_store)):
    success = await store.acknowledge_anomaly(request.anomaly_id)
    if success:
        return AcknowledgeResponse(success=True, message="Anomaly acknowledged")
    raise HTTPException(status_code=404, detail="Anomaly not found")

@router.get("/stats", response_model=StatsResponse)
async def get_stats(store: AsyncTimeSeriesStore = Depends(get_store)):
    stats = await store.get_stats()
    return StatsResponse(**stats)

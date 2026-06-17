"""
Telemetry endpoints.
"""
from typing import Optional
from fastapi import APIRouter, Depends, Request
from src.storage.timeseries import AsyncTimeSeriesStore
from src.api.schemas import TelemetryResponse

router = APIRouter()

async def get_store(request: Request) -> AsyncTimeSeriesStore:
    return request.app.state.store

@router.get("", response_model=list[TelemetryResponse])
async def get_telemetry(limit: int = 50, device_id: Optional[str] = None, store: AsyncTimeSeriesStore = Depends(get_store)):
    readings = await store.get_latest_readings(limit=limit, device_id=device_id)
    return readings

@router.get("/{device_id}", response_model=list[TelemetryResponse])
async def get_telemetry_for_device(device_id: str, limit: int = 50, store: AsyncTimeSeriesStore = Depends(get_store)):
    readings = await store.get_latest_readings(limit=limit, device_id=device_id)
    return readings

"""
FastAPI application entry point.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime, timezone

from src.config import settings
from src.storage.timeseries import AsyncTimeSeriesStore
from src.api.schemas import HealthResponse
from src.api.routes.telemetry import router as telemetry_router
from src.api.routes.anomalies import router as anomalies_router
from src.api.routes.alerts import router as alerts_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create AsyncTimeSeriesStore, connect, store on app.state
    store = AsyncTimeSeriesStore(settings.sqlite_db_path)
    await store.connect()
    app.state.store = store
    yield
    # Shutdown: close store
    await store.close()


app = FastAPI(
    title="IoT Telemetry Analyzer API",
    description="AI-powered IoT telemetry pipeline with anomaly detection",
    version="0.1.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(telemetry_router, prefix="/telemetry", tags=["Telemetry"])
app.include_router(anomalies_router, prefix="/anomalies", tags=["Anomalies"])
app.include_router(alerts_router, prefix="/alerts", tags=["Alerts"])


@app.get("/", response_model=HealthResponse)
async def root():
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now(timezone.utc)
    )

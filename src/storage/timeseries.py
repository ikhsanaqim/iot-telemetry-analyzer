"""
SQLite time series storage with both sync and async interfaces.

The subscriber (sync) writes data. The FastAPI app (async) reads data.
SQLite is configured with WAL mode to allow concurrent reads and writes.
"""
import os
import sqlite3
import json
import logging
from typing import Optional
import aiosqlite

from src.ingestion.parser import TelemetryReading, AnomalyRecord

logger = logging.getLogger(__name__)

# DATABASE SCHEMA (create with IF NOT EXISTS on init):
SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    reading_id   TEXT PRIMARY KEY,
    device_id    TEXT NOT NULL,
    timestamp    TEXT NOT NULL,        -- ISO 8601 UTC string
    sensor_type  TEXT NOT NULL,
    value        REAL NOT NULL,
    unit         TEXT NOT NULL,
    latitude     REAL,
    longitude    REAL,
    metadata     TEXT DEFAULT '{}',    -- JSON string
    created_at   TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_readings_device
    ON readings(device_id);
CREATE INDEX IF NOT EXISTS idx_readings_timestamp
    ON readings(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_readings_sensor_type
    ON readings(sensor_type);

CREATE TABLE IF NOT EXISTS anomalies (
    anomaly_id      TEXT PRIMARY KEY,
    reading_id      TEXT NOT NULL REFERENCES readings(reading_id),
    z_score         REAL NOT NULL,
    rolling_mean    REAL NOT NULL,
    rolling_std     REAL NOT NULL,
    severity        TEXT NOT NULL,       -- "low"|"medium"|"high"|"critical"
    llm_explanation TEXT,
    acknowledged    INTEGER DEFAULT 0,   -- 0=false, 1=true
    detected_at     TEXT NOT NULL,        -- ISO 8601
    created_at      TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_anomalies_severity
    ON anomalies(severity);
CREATE INDEX IF NOT EXISTS idx_anomalies_detected_at
    ON anomalies(detected_at DESC);
"""


class TimeSeriesStore:
    """Synchronous interface for the subscriber process."""

    def __init__(self, db_path: str):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def store_reading(self, reading: TelemetryReading) -> None:
        try:
            self.conn.execute(
                """
                INSERT INTO readings (
                    reading_id, device_id, timestamp, sensor_type, value, unit,
                    latitude, longitude, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    reading.reading_id,
                    reading.device_id,
                    reading.timestamp.isoformat(),
                    reading.sensor_type,
                    reading.value,
                    reading.unit,
                    reading.latitude,
                    reading.longitude,
                    json.dumps(reading.metadata),
                )
            )
            self.conn.commit()
        except Exception as e:
            logger.error(f"Failed to store reading: {e}")

    def store_anomaly(self, anomaly: AnomalyRecord) -> None:
        try:
            self.store_reading(anomaly.reading)
            self.conn.execute(
                """
                INSERT INTO anomalies (
                    anomaly_id, reading_id, z_score, rolling_mean, rolling_std,
                    severity, llm_explanation, acknowledged, detected_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    anomaly.anomaly_id,
                    anomaly.reading.reading_id,
                    anomaly.z_score,
                    anomaly.rolling_mean,
                    anomaly.rolling_std,
                    anomaly.severity,
                    anomaly.llm_explanation,
                    1 if anomaly.acknowledged else 0,
                    anomaly.detected_at.isoformat(),
                )
            )
            self.conn.commit()
        except Exception as e:
            logger.error(f"Failed to store anomaly: {e}")

    def close(self) -> None:
        self.conn.close()


class AsyncTimeSeriesStore:
    """Async interface for the FastAPI process. Uses aiosqlite."""

    def __init__(self, db_path: str):
        self._db_path = db_path
        self._db: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        self._db = await aiosqlite.connect(self._db_path)
        self._db.row_factory = sqlite3.Row
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.executescript(SCHEMA)
        await self._db.commit()

    async def close(self) -> None:
        if self._db:
            await self._db.close()

    async def get_latest_readings(
        self, limit: int = 50, device_id: Optional[str] = None
    ) -> list[dict]:
        query = "SELECT * FROM readings"
        params = []
        if device_id:
            query += " WHERE device_id = ?"
            params.append(device_id)
        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        async with self._db.execute(query, params) as cursor:
            rows = await cursor.fetchall()
            results = []
            for row in rows:
                row_dict = dict(row)
                row_dict['metadata'] = json.loads(row_dict['metadata'])
                results.append(row_dict)
            return results

    async def get_anomalies(
        self,
        severity: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[dict]:
        query = """
        SELECT a.*, r.device_id, r.sensor_type, r.value, r.unit,
               r.latitude, r.longitude, r.timestamp as reading_timestamp
        FROM anomalies a
        JOIN readings r ON a.reading_id = r.reading_id
        """
        params = []
        if severity:
            query += " WHERE a.severity = ?"
            params.append(severity)
        query += " ORDER BY a.detected_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        async with self._db.execute(query, params) as cursor:
            return [dict(row) for row in await cursor.fetchall()]

    async def get_anomaly_by_id(self, anomaly_id: str) -> Optional[dict]:
        query = """
        SELECT a.*, r.device_id, r.sensor_type, r.value, r.unit,
               r.latitude, r.longitude, r.timestamp as reading_timestamp
        FROM anomalies a
        JOIN readings r ON a.reading_id = r.reading_id
        WHERE a.anomaly_id = ?
        """
        async with self._db.execute(query, (anomaly_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def acknowledge_anomaly(self, anomaly_id: str) -> bool:
        query = "UPDATE anomalies SET acknowledged = 1 WHERE anomaly_id = ?"
        async with self._db.execute(query, (anomaly_id,)) as cursor:
            await self._db.commit()
            return cursor.rowcount > 0

    async def get_stats(self) -> dict:
        stats = {
            "total_readings": 0,
            "total_anomalies": 0,
            "anomalies_by_severity": {"low": 0, "medium": 0, "high": 0, "critical": 0},
            "unacknowledged_count": 0,
            "latest_reading_time": None,
        }

        async with self._db.execute("SELECT COUNT(*) as count FROM readings") as cursor:
            row = await cursor.fetchone()
            stats["total_readings"] = row["count"] if row else 0

        async with self._db.execute("SELECT COUNT(*) as count FROM anomalies") as cursor:
            row = await cursor.fetchone()
            stats["total_anomalies"] = row["count"] if row else 0

        async with self._db.execute("SELECT severity, COUNT(*) as count FROM anomalies GROUP BY severity") as cursor:
            rows = await cursor.fetchall()
            for row in rows:
                if row["severity"] in stats["anomalies_by_severity"]:
                    stats["anomalies_by_severity"][row["severity"]] = row["count"]

        async with self._db.execute("SELECT COUNT(*) as count FROM anomalies WHERE acknowledged = 0") as cursor:
            row = await cursor.fetchone()
            stats["unacknowledged_count"] = row["count"] if row else 0

        async with self._db.execute("SELECT timestamp FROM readings ORDER BY timestamp DESC LIMIT 1") as cursor:
            row = await cursor.fetchone()
            stats["latest_reading_time"] = row["timestamp"] if row else None

        return stats

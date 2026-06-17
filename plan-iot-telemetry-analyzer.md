# 📡 IoT Telemetry Analyzer — Implementation Plan

> **Purpose of this document**: This is a _prescriptive_ implementation specification. Every file, function signature, data model, configuration value, and design trade-off is documented explicitly so that **any AI model or developer can implement the complete system without asking clarifying questions**.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Architecture Diagram](#2-architecture-diagram)
3. [Technology Stack & Versions](#3-technology-stack--versions)
4. [Project Structure (File Tree)](#4-project-structure-file-tree)
5. [Environment & Configuration](#5-environment--configuration)
6. [Data Models (Pydantic Schemas)](#6-data-models-pydantic-schemas)
7. [Module-by-Module Implementation](#7-module-by-module-implementation)
   - 7.1 [Simulator — `src/simulator/`](#71-simulator--srcsimulator)
   - 7.2 [Ingestion — `src/ingestion/`](#72-ingestion--srcingestion)
   - 7.3 [Detection — `src/detection/`](#73-detection--srcdetection)
   - 7.4 [Storage — `src/storage/`](#74-storage--srcstorage)
   - 7.5 [API — `src/api/`](#75-api--srcapi)
   - 7.6 [Dashboard — `app.py`](#76-dashboard--apppy)
8. [Docker Compose (Mosquitto)](#8-docker-compose-mosquitto)
9. [Tests](#9-tests)
10. [Build, Run & Verification](#10-build-run--verification)
11. [Implementation Order](#11-implementation-order)
12. [Design Decisions Log](#12-design-decisions-log)

---

## 1. Project Overview

`iot-telemetry-analyzer` simulates IoT sensor data from satellite-connected remote devices, detects anomalies using a two-layer approach (statistical thresholding + LLM explanation), and exposes results via a FastAPI REST endpoint with a Streamlit dashboard.

**Core value proposition**: Raw sensor readings → anomaly detection → human-readable explanation → actionable alert, all within a self-contained local pipeline.

**Domain context**: Models satellite-connected IoT deployments where sensors in remote locations (ships, farms, mining sites) transmit readings via satellite connectivity. The AI layer converts raw telemetry into actionable client alerts.

---

## 2. Architecture Diagram

```mermaid
graph TD
    subgraph Simulation ["🔧 Data Simulation"]
        A["MQTT Publisher<br/><i>paho-mqtt</i>"] -->|publishes every 5s| B[MQTT Broker<br/><i>Mosquitto local</i>]
    end

    subgraph Ingestion ["📥 Ingestion"]
        B -->|subscribe| C["MQTT Subscriber<br/><i>async listener</i>"]
        C --> D["Telemetry Parser<br/><i>Pydantic validation</i>"]
    end

    subgraph Detection ["🔍 Anomaly Detection"]
        D --> E["Statistical Detector<br/><i>z-score · rolling window</i>"]
        E -->|anomaly flagged| F["LLM Explainer<br/><i>LangChain + OpenRouter</i>"]
        E -->|normal| G[Time Series Store<br/><i>SQLite</i>]
        F --> G
    end

    subgraph API ["🌐 REST API"]
        G --> H["FastAPI<br/>/telemetry · /anomalies · /alerts"]
    end

    subgraph UI ["📊 Dashboard"]
        H --> I["Streamlit<br/>real-time charts + alert feed"]
    end
```

**Data flow (step by step)**:

1. `publisher.py` generates simulated sensor readings and publishes them to MQTT topic `iot/telemetry/{device_id}`.
2. Mosquitto broker routes messages to all subscribers.
3. `subscriber.py` receives messages, calls `parser.py` to validate via Pydantic.
4. Valid readings are passed to `statistical.py` which maintains a per-device rolling window and computes z-scores.
5. If `|z_score| >= 3.0`, the reading is flagged as anomalous. `explainer.py` calls the LLM to generate a human-readable explanation.
6. All readings (normal + anomalous) are persisted to SQLite via `timeseries.py`.
7. FastAPI serves the stored data through REST endpoints.
8. Streamlit dashboard polls the FastAPI endpoints and renders live charts.

---

## 3. Technology Stack & Versions

| Component | Package | Version Constraint | Why This Choice |
|---|---|---|---|
| Language | Python | `>=3.11,<3.13` | f-string improvements, `tomllib` stdlib, `asyncio` `TaskGroup` |
| Message broker | Eclipse Mosquitto | `2.0.x` (Docker) | Industry-standard lightweight MQTT broker |
| MQTT client | `paho-mqtt` | `>=2.0.0,<3.0.0` | Official Eclipse MQTT client for Python. v2 has breaking API changes vs v1 — use v2 API |
| Data validation | `pydantic` | `>=2.5.0,<3.0.0` | Schema enforcement, serialization, FastAPI integration |
| Settings | `pydantic-settings` | `>=2.1.0,<3.0.0` | `.env` file loading, type-safe settings |
| Statistical compute | `numpy` | `>=1.26.0,<3.0.0` | Rolling mean, std, z-score computation |
| LLM framework | `langchain` | `>=0.3.0,<1.0.0` | Prompt template + chain orchestration |
| LLM provider | `langchain-openai` | `>=0.2.0,<1.0.0` | OpenAI-compatible client (used with OpenRouter base URL) |
| REST API | `fastapi` | `>=0.115.0,<1.0.0` | Async, auto-generated OpenAPI docs, Pydantic native |
| ASGI server | `uvicorn[standard]` | `>=0.30.0,<1.0.0` | Production-ready ASGI server |
| Database | `aiosqlite` | `>=0.20.0,<1.0.0` | Async SQLite for non-blocking DB access |
| Dashboard | `streamlit` | `>=1.38.0,<2.0.0` | Rapid data app prototyping |
| Charts | `plotly` | `>=5.22.0,<6.0.0` | Interactive time series charts |
| HTTP client | `httpx` | `>=0.27.0,<1.0.0` | Async HTTP client for Streamlit → FastAPI calls |
| Testing | `pytest` | `>=8.0.0,<9.0.0` | Test runner |
| Testing (async) | `pytest-asyncio` | `>=0.23.0,<1.0.0` | Async test support |
| Testing (API) | `httpx` | (reused) | `TestClient` alternative for async FastAPI testing |

---

## 4. Project Structure (File Tree)

```
iot-telemetry-analyzer/
├── src/
│   ├── __init__.py                 # empty
│   ├── config.py                   # Pydantic Settings (loads .env)
│   ├── simulator/
│   │   ├── __init__.py             # empty
│   │   ├── profiles.py            # sensor behavior profiles
│   │   └── publisher.py           # MQTT publisher (CLI entry)
│   ├── ingestion/
│   │   ├── __init__.py             # empty
│   │   ├── parser.py              # Pydantic validation
│   │   └── subscriber.py         # Async MQTT subscriber (CLI entry)
│   ├── detection/
│   │   ├── __init__.py             # empty
│   │   ├── statistical.py        # z-score + rolling window
│   │   └── explainer.py          # LangChain LLM explainer
│   ├── storage/
│   │   ├── __init__.py             # empty
│   │   └── timeseries.py         # SQLite async store
│   └── api/
│       ├── __init__.py             # empty
│       ├── main.py                # FastAPI app instance + lifespan
│       ├── schemas.py             # API request/response models
│       └── routes/
│           ├── __init__.py         # empty
│           ├── telemetry.py       # GET /telemetry endpoints
│           ├── anomalies.py       # GET /anomalies endpoints
│           └── alerts.py          # GET/POST /alerts endpoints
├── tests/
│   ├── __init__.py                 # empty
│   ├── conftest.py                # shared fixtures
│   ├── test_detection.py          # statistical detector tests
│   ├── test_parser.py             # parser tests
│   └── test_api.py                # FastAPI endpoint tests
├── mosquitto/
│   └── mosquitto.conf             # Mosquitto broker config
├── docker-compose.yml             # Mosquitto service
├── app.py                         # Streamlit dashboard
├── .env.example                   # environment variable template
├── requirements.txt               # pip dependencies
├── pyproject.toml                 # project metadata (PEP 621)
├── README.md                      # user-facing README (short)
└── .gitignore
```

**Note**: Every `__init__.py` is an empty file. They exist solely to make the directories importable as Python packages.

---

## 5. Environment & Configuration

### 5.1 `.env.example`

```env
# MQTT Broker
MQTT_BROKER_HOST=localhost
MQTT_BROKER_PORT=1883
MQTT_TOPIC_PREFIX=iot/telemetry

# OpenRouter LLM API
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxx
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=openai/gpt-4o-mini

# Database
SQLITE_DB_PATH=data/telemetry.db

# API
API_HOST=0.0.0.0
API_PORT=8000

# Simulator defaults
SIMULATOR_NUM_DEVICES=10
SIMULATOR_INTERVAL_SECONDS=5
SIMULATOR_ANOMALY_RATE=0.05
```

### 5.2 `src/config.py` — Settings Class

```python
"""
Centralized configuration via pydantic-settings.
Reads from .env file in project root. All modules import `settings` from here.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # MQTT
    mqtt_broker_host: str = "localhost"
    mqtt_broker_port: int = 1883
    mqtt_topic_prefix: str = "iot/telemetry"

    # OpenRouter
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "openai/gpt-4o-mini"

    # Database
    sqlite_db_path: str = "data/telemetry.db"

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Simulator
    simulator_num_devices: int = 10
    simulator_interval_seconds: int = 5
    simulator_anomaly_rate: float = 0.05


settings = Settings()
```

**Design decision**: A single `settings` singleton is imported by all modules. This avoids scattered `os.getenv()` calls and provides type validation at startup. If a required setting is missing, Pydantic raises a clear `ValidationError` before any business logic runs.

### 5.3 `.gitignore`

```gitignore
__pycache__/
*.pyc
.env
data/
*.db
.venv/
venv/
dist/
*.egg-info/
.pytest_cache/
```

### 5.4 `pyproject.toml`

```toml
[project]
name = "iot-telemetry-analyzer"
version = "0.1.0"
description = "AI-powered IoT telemetry pipeline with anomaly detection and REST API"
requires-python = ">=3.11"

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

---

## 6. Data Models (Pydantic Schemas)

All models used across the system are defined in two locations:
- **`src/ingestion/parser.py`** — Internal domain models (used by simulator, ingestion, detection, storage)
- **`src/api/schemas.py`** — API-facing request/response models (used by FastAPI routes)

### 6.1 Internal Domain Models (`src/ingestion/parser.py`)

```python
"""
Pydantic models for internal telemetry data flow.
These are used from simulation through storage — NOT for API responses.
"""
from datetime import datetime, timezone
from typing import Literal, Optional
from pydantic import BaseModel, Field
import uuid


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
```

**Design decision — flat `latitude`/`longitude` instead of `tuple[float, float]`**: SQLite stores flat columns more naturally than serialized tuples. JSON serialization is also simpler. Two nullable floats are clearer than one nullable tuple.

**Design decision — `sensor_type` does not include `"gps"`**: GPS coordinates are metadata about the device location, not a sensor value. They are stored as `latitude`/`longitude` on every reading. This avoids a `value` field that means different things depending on sensor type.

### 6.2 Severity Classification Rules

The severity is determined by the absolute z-score value:

| Absolute Z-Score | Severity |
|---|---|
| `3.0 ≤ |z| < 4.0` | `low` |
| `4.0 ≤ |z| < 5.0` | `medium` |
| `5.0 ≤ |z| < 7.0` | `high` |
| `|z| ≥ 7.0` | `critical` |

Values with `|z| < 3.0` are **not** anomalies and do not generate an `AnomalyRecord`.

---

## 7. Module-by-Module Implementation

### 7.1 Simulator — `src/simulator/`

#### 7.1.1 `src/simulator/profiles.py` — Sensor Behavior Profiles

This module defines how each sensor type generates values. The goal is **realistic-looking data**, not random noise.

```python
"""
Sensor behavior profiles for the IoT simulator.

Each profile defines:
- base_value: center of the normal range
- noise_std: standard deviation of gaussian noise added each tick
- drift_rate: slow linear drift per tick (simulates sensor aging)
- seasonal_amplitude: amplitude of sinusoidal seasonal variation
- seasonal_period_ticks: how many ticks make one full seasonal cycle
- unit: measurement unit string

Anomalies are injected externally by the publisher, NOT inside profiles.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class SensorProfile:
    sensor_type: str
    base_value: float
    noise_std: float
    drift_rate: float           # value added per tick (cumulative)
    seasonal_amplitude: float
    seasonal_period_ticks: int  # one full sine wave cycle
    unit: str
    anomaly_spike_magnitude: float  # how far to push value when injecting anomaly


# Pre-defined profiles
PROFILES: dict[str, SensorProfile] = {
    "temperature": SensorProfile(
        sensor_type="temperature",
        base_value=28.0,        # 28°C baseline (tropical remote site)
        noise_std=1.5,
        drift_rate=0.002,       # slow upward drift (sensor aging)
        seasonal_amplitude=5.0, # ±5°C seasonal swing
        seasonal_period_ticks=720,  # 720 ticks × 5s = 1 hour cycle (accelerated)
        unit="°C",
        anomaly_spike_magnitude=20.0,
    ),
    "pressure": SensorProfile(
        sensor_type="pressure",
        base_value=1013.25,     # standard atmospheric pressure
        noise_std=2.0,
        drift_rate=0.0,
        seasonal_amplitude=10.0,
        seasonal_period_ticks=1440,
        unit="hPa",
        anomaly_spike_magnitude=50.0,
    ),
    "humidity": SensorProfile(
        sensor_type="humidity",
        base_value=65.0,        # 65% RH
        noise_std=3.0,
        drift_rate=-0.001,
        seasonal_amplitude=15.0,
        seasonal_period_ticks=720,
        unit="%",
        anomaly_spike_magnitude=30.0,
    ),
    "signal_strength": SensorProfile(
        sensor_type="signal_strength",
        base_value=-65.0,       # -65 dBm (decent satellite signal)
        noise_std=5.0,
        drift_rate=-0.005,      # signal degrades over time
        seasonal_amplitude=3.0,
        seasonal_period_ticks=2880,
        unit="dBm",
        anomaly_spike_magnitude=-25.0,  # signal drops sharply
    ),
}
```

**Key behavior**:
- **Normal value** at tick `t` = `base_value + noise + drift * t + seasonal_amplitude * sin(2π * t / period)`
- **Anomaly value** = `normal_value + anomaly_spike_magnitude` (only when anomaly injection triggers)

#### 7.1.2 `src/simulator/publisher.py` — MQTT Publisher

```python
"""
MQTT sensor data publisher. Simulates N devices, each producing readings
at a configurable interval. Publishes JSON to topic: iot/telemetry/{device_id}

CLI usage:
    python -m src.simulator.publisher
    python -m src.simulator.publisher --devices 20 --interval 3 --anomaly-rate 0.1

Implementation requirements:
1. Parse CLI args with argparse (--devices, --interval, --anomaly-rate)
   Defaults come from settings if not provided on CLI.
2. Generate device IDs as: SEN-001, SEN-002, ..., SEN-{N:03d}
3. Each device is assigned a random sensor_type from PROFILES keys.
   Device-to-sensor-type mapping is fixed at startup (stored in a dict).
4. Each device has a random (latitude, longitude) generated once at startup:
   - latitude: uniform random in [-6.0, -2.0] (Kalimantan, Indonesia)
   - longitude: uniform random in [110.0, 117.0]
5. Main loop runs forever. On each tick:
   a. For each device, compute the current value using its SensorProfile:
      tick_counter starts at 0 and increments each iteration.
      value = base_value
            + random.gauss(0, noise_std)
            + drift_rate * tick_counter
            + seasonal_amplitude * math.sin(2 * math.pi * tick_counter / seasonal_period_ticks)
   b. With probability anomaly_rate, add anomaly_spike_magnitude to value.
   c. Construct a TelemetryReading object.
   d. Serialize to JSON (model_dump(mode="json")) and publish to
      topic: f"{settings.mqtt_topic_prefix}/{device_id}"
      QoS = 1 (at least once delivery)
   e. Print a one-line log: "[{timestamp}] Published {device_id} {sensor_type}={value:.2f} {unit}"
      If anomaly was injected, append " ⚠ ANOMALY INJECTED"
6. Sleep for `interval` seconds between ticks.
7. Use paho-mqtt v2 API:
   - client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
   - client.connect(host, port)
   - client.loop_start()  # background network loop
   - Publish in the main loop
   - Handle SIGINT/SIGTERM gracefully: client.loop_stop(), client.disconnect()
8. The __main__ block should call a main() function.
"""
```

**paho-mqtt v2 API usage pattern** (this is critical — v2 has different API from v1):

```python
import paho.mqtt.client as mqtt

# v2 API — MUST pass CallbackAPIVersion
client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.connect(host, port)
client.loop_start()

# Publishing
client.publish(topic, payload, qos=1)

# Cleanup
client.loop_stop()
client.disconnect()
```

---

### 7.2 Ingestion — `src/ingestion/`

#### 7.2.1 `src/ingestion/parser.py`

Contains the Pydantic models defined in Section 6.1. Additionally, implement:

```python
def parse_telemetry(raw_json: str) -> TelemetryReading | None:
    """
    Parse raw JSON string into a TelemetryReading.
    Returns None if validation fails (logs warning, does not raise).
    
    Implementation:
    1. Try json.loads(raw_json) — catch json.JSONDecodeError, log, return None.
    2. Try TelemetryReading.model_validate(data) — catch ValidationError, log, return None.
    3. Return validated TelemetryReading.
    
    Use Python's built-in logging module with logger = logging.getLogger(__name__).
    """
```

#### 7.2.2 `src/ingestion/subscriber.py`

```python
"""
Async MQTT subscriber that listens to iot/telemetry/# and processes messages
through the detection pipeline.

CLI usage:
    python -m src.ingestion.subscriber

Implementation requirements:
1. Subscribe to topic: f"{settings.mqtt_topic_prefix}/#" (wildcard for all devices).
2. On each message received:
   a. Call parse_telemetry(message.payload.decode("utf-8"))
   b. If parsing succeeds:
      - Call detector.check(reading) from src.detection.statistical
      - detector.check() returns Optional[AnomalyRecord]
      - If anomaly detected:
        * Call explainer.explain(anomaly) from src.detection.explainer
        * Store anomaly via storage.store_anomaly(anomaly)
      - Always: store reading via storage.store_reading(reading)
   c. If parsing fails, skip (already logged by parser).
3. Use paho-mqtt v2 API with callback-based message handling:
   - client.on_message = on_message_callback
   - The callback should use asyncio.run_coroutine_threadsafe() to bridge
     the sync callback to async storage/detection calls.
   - OR: use a simpler approach with synchronous code throughout
     (recommended if complexity is a concern — aiosqlite can be replaced
     with synchronous sqlite3 in the subscriber context, only FastAPI
     strictly needs async).

RECOMMENDED SIMPLER APPROACH (use this):
   - Keep subscriber fully synchronous using paho-mqtt's blocking loop_forever().
   - Use synchronous sqlite3 calls in the subscriber thread.
   - The FastAPI process runs separately and reads the same SQLite file.
   - This avoids async/sync bridging complexity entirely.

4. Handle SIGINT/SIGTERM: disconnect cleanly.
5. The __main__ block should call a main() function.
"""
```

**Design decision — synchronous subscriber**: MQTT callbacks in paho-mqtt are inherently synchronous (called from the network thread). Bridging to asyncio adds complexity with no performance benefit for this throughput level (~2 msgs/sec). The subscriber writes to SQLite synchronously; the FastAPI process reads asynchronously via aiosqlite. SQLite handles concurrent readers safely with WAL mode enabled.

---

### 7.3 Detection — `src/detection/`

#### 7.3.1 `src/detection/statistical.py`

```python
"""
Statistical anomaly detector using z-score with per-device rolling windows.

Implementation requirements:

class StatisticalDetector:
    def __init__(self, window_size: int = 100):
        '''
        Args:
            window_size: number of recent readings to keep per device+sensor_type.
        
        Internal state:
            self._windows: dict[str, deque[float]]
                Key = f"{device_id}:{sensor_type}"
                Value = deque(maxlen=window_size) of recent values.
        '''

    def check(self, reading: TelemetryReading) -> Optional[AnomalyRecord]:
        '''
        Process a new reading and return AnomalyRecord if anomalous.
        
        Steps:
        1. Build key = f"{reading.device_id}:{reading.sensor_type}"
        2. Get or create deque for this key.
        3. If deque has fewer than 10 values:
           - Append value, return None (not enough data for statistics).
        4. Compute rolling_mean = np.mean(window)
                   rolling_std = np.std(window)
        5. Guard: if rolling_std < 1e-9, set rolling_std = 1e-9
           (avoid division by zero for constant signals)
        6. z_score = (reading.value - rolling_mean) / rolling_std
        7. Append reading.value to deque (AFTER computing z-score,
           so current value doesn't influence its own statistics).
        8. If abs(z_score) >= 3.0:
           - Determine severity per Section 6.2 rules.
           - Return AnomalyRecord(
                reading=reading,
                z_score=z_score,
                rolling_mean=rolling_mean,
                rolling_std=rolling_std,
                severity=severity,
             )
        9. Else return None.
        '''

    @staticmethod
    def _classify_severity(z_score: float) -> str:
        '''
        Classify severity based on absolute z-score.
        3.0-4.0 → "low", 4.0-5.0 → "medium", 5.0-7.0 → "high", ≥7.0 → "critical"
        '''
```

**Design decision — `window_size=100`**: With 5-second intervals, 100 readings = ~8 minutes of history. This is long enough to establish a stable baseline but short enough to adapt to genuine environmental changes (e.g., day/night temperature shifts).

**Design decision — append AFTER computing z-score**: If the current value is included in the window before computing statistics, a large outlier inflates the standard deviation, making the z-score lower. This would cause the detector to miss some anomalies.

#### 7.3.2 `src/detection/explainer.py`

```python
"""
LLM-based anomaly explainer using LangChain + OpenRouter.

Implementation requirements:

class AnomalyExplainer:
    def __init__(self):
        '''
        Initialize LangChain components:
        1. Create ChatOpenAI instance:
           - model = settings.openrouter_model
           - openai_api_key = settings.openrouter_api_key
           - openai_api_base = settings.openrouter_base_url
           - temperature = 0.3 (low for consistent, factual explanations)
           - max_tokens = 200
        
        2. Create PromptTemplate with the template below.
        3. Create chain = prompt | llm | StrOutputParser()
        '''

    def explain(self, anomaly: AnomalyRecord) -> str:
        '''
        Generate a human-readable explanation for the anomaly.
        
        1. Invoke the chain with variables extracted from anomaly.
        2. Return the string response.
        3. If LLM call fails (network error, rate limit, invalid key):
           - Log the error with logger.error(...)
           - Return a fallback string:
             f"Anomaly detected: {anomaly.reading.sensor_type} reading "
             f"{anomaly.reading.value}{anomaly.reading.unit} at device "
             f"{anomaly.reading.device_id} (z-score: {anomaly.z_score:.2f}). "
             f"LLM explanation unavailable."
           - Do NOT re-raise the exception. The pipeline must not crash
             because the LLM is down.
        '''

PROMPT TEMPLATE (use exactly this):

    '''You are an IoT telemetry analyst for satellite-connected remote sensors.
    
    A sensor reading has been flagged as anomalous by the statistical detection system.
    Analyze the reading and provide a concise explanation.
    
    Device: {device_id}
    Sensor Type: {sensor_type}
    Value: {value} {unit}
    Location: ({latitude}, {longitude})
    Timestamp: {timestamp}
    
    Statistical Context:
    - Rolling Mean: {rolling_mean:.2f}
    - Rolling Std: {rolling_std:.2f}
    - Z-Score: {z_score:.2f}
    - Severity: {severity}
    
    Provide:
    1. A one-sentence summary of the anomaly.
    2. Two to three probable causes (sensor malfunction, environmental factors, etc.).
    3. A recommended action.
    
    Keep the total response under 100 words.'''
"""
```

**Design decision — `temperature=0.3`**: Low temperature produces consistent, factual explanations. We don't want creative storytelling for alert messages.

**Design decision — fallback on LLM failure**: The pipeline must be resilient. If the LLM API is down, slow, or misconfigured, the anomaly is still recorded with a basic fallback explanation. No data is lost.

**Design decision — `max_tokens=200`**: Prompt asks for <100 words. 200 tokens provides ample margin without allowing the model to generate excessively long responses.

---

### 7.4 Storage — `src/storage/`

#### 7.4.1 `src/storage/timeseries.py`

```python
"""
SQLite time series storage with both sync and async interfaces.

The subscriber (sync) writes data. The FastAPI app (async) reads data.
SQLite is configured with WAL mode to allow concurrent reads and writes.

Implementation requirements:

DATABASE SCHEMA (create with IF NOT EXISTS on init):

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


class TimeSeriesStore:
    '''Synchronous interface for the subscriber process.'''

    def __init__(self, db_path: str):
        '''
        1. Create parent directories if needed: os.makedirs(os.path.dirname(db_path), exist_ok=True)
        2. Connect to SQLite: sqlite3.connect(db_path)
        3. Enable WAL mode: conn.execute("PRAGMA journal_mode=WAL")
        4. Create tables with schema above.
        5. conn.commit()
        '''

    def store_reading(self, reading: TelemetryReading) -> None:
        '''Insert one row into readings table. Use reading.model_dump().
           Serialize metadata dict to JSON string: json.dumps(reading.metadata)
           Serialize timestamp: reading.timestamp.isoformat()'''

    def store_anomaly(self, anomaly: AnomalyRecord) -> None:
        '''Insert the reading first (call store_reading), then insert anomaly row.
           Map anomaly.acknowledged (bool) to int (0 or 1).'''

    def close(self) -> None:
        '''Close the SQLite connection.'''


class AsyncTimeSeriesStore:
    '''Async interface for the FastAPI process. Uses aiosqlite.'''

    def __init__(self, db_path: str):
        '''Store db_path. Connection is opened lazily.'''
        self._db_path = db_path
        self._db: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        '''Open aiosqlite connection. Enable WAL mode. Create tables (idempotent).'''

    async def close(self) -> None:
        '''Close aiosqlite connection if open.'''

    async def get_latest_readings(
        self, limit: int = 50, device_id: Optional[str] = None
    ) -> list[dict]:
        '''
        SELECT * FROM readings
        WHERE device_id = ? (if provided)
        ORDER BY timestamp DESC
        LIMIT ?

        Return list of dicts using aiosqlite row_factory = sqlite3.Row.
        Parse metadata back from JSON string to dict.
        '''

    async def get_anomalies(
        self,
        severity: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[dict]:
        '''
        SELECT a.*, r.device_id, r.sensor_type, r.value, r.unit,
               r.latitude, r.longitude, r.timestamp as reading_timestamp
        FROM anomalies a
        JOIN readings r ON a.reading_id = r.reading_id
        WHERE a.severity = ? (if provided)
        ORDER BY a.detected_at DESC
        LIMIT ? OFFSET ?
        '''

    async def get_anomaly_by_id(self, anomaly_id: str) -> Optional[dict]:
        '''Same JOIN as above, filtered by anomaly_id. Return None if not found.'''

    async def acknowledge_anomaly(self, anomaly_id: str) -> bool:
        '''
        UPDATE anomalies SET acknowledged = 1 WHERE anomaly_id = ?
        Return True if a row was updated, False if anomaly_id not found.
        '''

    async def get_stats(self) -> dict:
        '''
        Return aggregate stats:
        {
            "total_readings": int,
            "total_anomalies": int,
            "anomalies_by_severity": {"low": int, "medium": int, "high": int, "critical": int},
            "unacknowledged_count": int,
            "latest_reading_time": str or None,
        }
        '''
"""
```

**Design decision — WAL mode**: Write-Ahead Logging allows the subscriber to write while FastAPI reads concurrently. Without WAL, readers block writers and vice versa.

**Design decision — separate sync/async classes**: The subscriber runs synchronously (paho-mqtt callback thread). FastAPI needs async. Rather than bridging with `asyncio.to_thread()`, two separate thin wrappers over the same schema are cleaner and more maintainable.

**Design decision — SQLite over PostgreSQL/TimescaleDB**: This is a demo project meant to run locally with zero external dependencies beyond Docker (for Mosquitto). SQLite is file-based, requires no server, and handles the throughput of ~2 writes/second trivially.

---

### 7.5 API — `src/api/`

#### 7.5.1 `src/api/schemas.py` — API Response Models

```python
"""
Pydantic models for API request/response serialization.
These are SEPARATE from the internal domain models in parser.py.

Why separate? API responses may include computed/joined fields that don't
exist on internal models, and API models may omit internal-only fields.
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
```

#### 7.5.2 `src/api/main.py` — FastAPI Application

```python
"""
FastAPI application entry point.

Implementation requirements:
1. Create FastAPI app with:
   - title = "IoT Telemetry Analyzer API"
   - description = "AI-powered IoT telemetry pipeline with anomaly detection"
   - version = "0.1.0"

2. Use lifespan context manager (NOT deprecated @app.on_event):

   @asynccontextmanager
   async def lifespan(app: FastAPI):
       # Startup: create AsyncTimeSeriesStore, connect, store on app.state
       store = AsyncTimeSeriesStore(settings.sqlite_db_path)
       await store.connect()
       app.state.store = store
       yield
       # Shutdown: close store
       await store.close()

3. Include routers:
   app.include_router(telemetry_router, prefix="/telemetry", tags=["Telemetry"])
   app.include_router(anomalies_router, prefix="/anomalies", tags=["Anomalies"])
   app.include_router(alerts_router, prefix="/alerts", tags=["Alerts"])

4. Add CORS middleware (allow all origins — this is a demo):
   app.add_middleware(CORSMiddleware, allow_origins=["*"], ...)

5. Root endpoint GET / returns HealthResponse.

6. Provide a get_store() dependency:
   async def get_store(request: Request) -> AsyncTimeSeriesStore:
       return request.app.state.store
"""
```

#### 7.5.3 `src/api/routes/telemetry.py`

```python
"""
Telemetry endpoints.

GET /telemetry
    Query params: limit (int, default=50), device_id (Optional[str])
    Returns: list[TelemetryResponse]
    Implementation: call store.get_latest_readings(limit, device_id)
    Convert each dict row to TelemetryResponse.

GET /telemetry/{device_id}
    Path param: device_id (str)
    Query params: limit (int, default=50)
    Returns: list[TelemetryResponse]
    Implementation: call store.get_latest_readings(limit, device_id)
    If empty list, still return 200 with empty list (device may not have data yet).
"""
```

#### 7.5.4 `src/api/routes/anomalies.py`

```python
"""
Anomaly endpoints.

GET /anomalies
    Query params: severity (Optional[str]), limit (int, default=20), offset (int, default=0)
    Returns: AnomalyListResponse
    Implementation:
    1. Call store.get_anomalies(severity, limit, offset)
    2. Transform each dict row:
       - Build ThresholdInfo(mean=row["rolling_mean"], std=row["rolling_std"], z_score=row["z_score"])
       - Build AnomalyResponse with all fields mapped
       - acknowledged: bool(row["acknowledged"])  # SQLite stores 0/1
    3. Return AnomalyListResponse(count=len(anomalies), anomalies=anomalies)

GET /anomalies/{anomaly_id}
    Path param: anomaly_id (str)
    Returns: AnomalyResponse
    Implementation:
    1. Call store.get_anomaly_by_id(anomaly_id)
    2. If None, raise HTTPException(status_code=404, detail="Anomaly not found")
    3. Transform and return.
"""
```

#### 7.5.5 `src/api/routes/alerts.py`

```python
"""
Alert management endpoints.

GET /alerts
    Alias for unacknowledged anomalies.
    Query params: limit (int, default=20)
    Returns: AnomalyListResponse
    Implementation: call store.get_anomalies(severity=None, limit=limit)
    then filter where acknowledged=False.

    (Alternative implementation: add a get_unacknowledged_anomalies method
    to AsyncTimeSeriesStore with WHERE acknowledged = 0. Either approach is acceptable.)

POST /alerts/acknowledge
    Body: AcknowledgeRequest (contains anomaly_id)
    Returns: AcknowledgeResponse
    Implementation:
    1. Call store.acknowledge_anomaly(body.anomaly_id)
    2. If True: return AcknowledgeResponse(success=True, message="Anomaly acknowledged")
    3. If False: raise HTTPException(status_code=404, detail="Anomaly not found")

GET /stats
    Returns: StatsResponse
    Implementation: call store.get_stats(), return StatsResponse(**stats)
"""
```

---

### 7.6 Dashboard — `app.py`

```python
"""
Streamlit dashboard for real-time monitoring.

Implementation requirements:
1. Page config:
   st.set_page_config(
       page_title="IoT Telemetry Analyzer",
       page_icon="📡",
       layout="wide",
   )

2. API base URL: read from env or default to "http://localhost:8000"

3. Layout (use st.columns and st.tabs):
   
   TOP ROW — 4 metric cards (st.metric):
   - Total Readings (from /stats)
   - Total Anomalies (from /stats)
   - Unacknowledged Alerts (from /stats)
   - Latest Reading Time (from /stats)

   TAB 1 — "📊 Live Telemetry":
   - Fetch latest 200 readings from GET /telemetry?limit=200
   - Create a Plotly line chart: x=timestamp, y=value, color=device_id
   - Use plotly.express.line() with facet_row="sensor_type" to show
     one subplot per sensor type.
   - Display the chart with st.plotly_chart(fig, use_container_width=True)

   TAB 2 — "⚠️ Anomalies":
   - Fetch anomalies from GET /anomalies?limit=50
   - Display as a styled dataframe with st.dataframe()
   - Color-code severity column (critical=red, high=orange, medium=yellow, low=blue)
   - For each anomaly, show an expandable section (st.expander) with the
     full LLM explanation.

   TAB 3 — "🔔 Active Alerts":
   - Fetch unacknowledged anomalies from GET /alerts?limit=50
   - Display each as a card with st.warning() or st.error() based on severity.
   - Each card has an "Acknowledge" button that POSTs to /alerts/acknowledge.

4. Auto-refresh: Use st.empty() + time.sleep(10) + st.rerun() pattern,
   OR use streamlit-autorefresh if simpler. Recommended: add a manual
   "🔄 Refresh" button in the sidebar for simplicity.

5. Sidebar:
   - "🔄 Refresh Data" button
   - Severity filter dropdown (all, low, medium, high, critical)
   - Device filter text input

6. Use httpx.Client() (synchronous) for API calls from Streamlit.
   Wrap all API calls in try/except:
   - If connection refused, show st.error("API not running. Start with: uvicorn src.api.main:app")
"""
```

---

## 8. Docker Compose (Mosquitto)

### 8.1 `docker-compose.yml`

```yaml
version: "3.8"

services:
  mosquitto:
    image: eclipse-mosquitto:2
    container_name: iot-mqtt-broker
    ports:
      - "1883:1883"   # MQTT
      - "9001:9001"   # WebSocket (optional)
    volumes:
      - ./mosquitto/mosquitto.conf:/mosquitto/config/mosquitto.conf
      - mosquitto_data:/mosquitto/data
      - mosquitto_log:/mosquitto/log
    restart: unless-stopped

volumes:
  mosquitto_data:
  mosquitto_log:
```

### 8.2 `mosquitto/mosquitto.conf`

```
# Mosquitto configuration for local development
# No authentication (dev only)

listener 1883
allow_anonymous true
persistence true
persistence_location /mosquitto/data/
log_dest file /mosquitto/log/mosquitto.log
log_type all
```

**Design decision — no auth on Mosquitto**: This is a local development broker. Adding TLS + username/password authentication adds setup complexity with no benefit for a portfolio demo. In production, you would use AWS IoT Core or Azure IoT Hub which handle auth natively.

---

## 9. Tests

### 9.1 `tests/conftest.py`

```python
"""
Shared pytest fixtures.

Fixtures to provide:
1. sample_reading() -> TelemetryReading
   Returns a valid reading with known values for deterministic testing.

2. sample_anomaly() -> AnomalyRecord
   Returns an anomaly built from sample_reading with z_score=5.5.

3. async_store(tmp_path) -> AsyncTimeSeriesStore
   Creates a temporary SQLite database, connects, yields store, then closes.
   Use tmp_path fixture from pytest for temp directory.

4. app_client(async_store) -> httpx.AsyncClient
   Creates FastAPI test app, overrides get_store dependency, returns
   httpx.AsyncClient configured with ASGITransport.
"""
```

### 9.2 `tests/test_detection.py`

```python
"""
Test the StatisticalDetector.

Tests to implement:
1. test_not_enough_data():
   - Create detector with window_size=100.
   - Feed 9 identical readings (value=25.0). Expect check() returns None each time.
   - (Fewer than 10 data points = not enough for statistics.)

2. test_normal_reading_not_flagged():
   - Feed 50 readings with value ≈ 25.0 ± 1.0 (use a fixed seed random).
   - Feed one more reading with value=26.0.
   - Expect check() returns None (within normal range).

3. test_anomaly_detected():
   - Feed 50 readings with value ≈ 25.0 ± 1.0.
   - Feed one reading with value=50.0 (clearly anomalous).
   - Expect check() returns AnomalyRecord with z_score > 3.0.

4. test_severity_classification():
   - Test _classify_severity() directly:
     - z=3.5 → "low"
     - z=4.5 → "medium"
     - z=6.0 → "high"
     - z=8.0 → "critical"

5. test_separate_windows_per_device():
   - Feed 50 readings for device "SEN-001" temperature.
   - Feed 50 readings for device "SEN-002" temperature (different baseline).
   - Feed anomalous reading for SEN-001. Expect detection based on SEN-001's window only.
"""
```

### 9.3 `tests/test_parser.py`

```python
"""
Test the telemetry parser.

Tests to implement:
1. test_valid_json_parses():
   - Provide valid JSON string. Expect TelemetryReading returned.

2. test_invalid_json_returns_none():
   - Provide malformed JSON string. Expect None returned, no exception raised.

3. test_missing_required_field_returns_none():
   - Provide JSON with missing device_id. Expect None returned.

4. test_invalid_sensor_type_returns_none():
   - Provide JSON with sensor_type="invalid_type". Expect None returned.
"""
```

### 9.4 `tests/test_api.py`

```python
"""
Test FastAPI endpoints using httpx.AsyncClient with ASGITransport.

Tests to implement:
1. test_health_endpoint():
   - GET / → 200, body has "status": "healthy"

2. test_get_telemetry_empty():
   - GET /telemetry → 200, returns empty list

3. test_get_anomalies_empty():
   - GET /anomalies → 200, returns {"count": 0, "anomalies": []}

4. test_get_stats():
   - GET /stats → 200, returns StatsResponse shape

5. test_acknowledge_nonexistent():
   - POST /alerts/acknowledge with unknown anomaly_id → 404

Setup: Use app_client fixture from conftest.py with empty temp database.

Use this pattern for async testing with FastAPI:
    from httpx import ASGITransport, AsyncClient

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/")
"""
```

---

## 10. Build, Run & Verification

### 10.1 Setup Commands

```bash
# 1. Clone and enter project
cd iot-telemetry-analyzer

# 2. Create virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy environment file
copy .env.example .env
# Edit .env and set OPENROUTER_API_KEY

# 5. Start MQTT broker
docker-compose up -d

# 6. Verify broker is running
docker ps  # should show iot-mqtt-broker
```

### 10.2 Running the Pipeline

**Three separate terminal windows:**

```bash
# Terminal 1: Simulator
python -m src.simulator.publisher

# Terminal 2: Subscriber (ingestion + detection)
python -m src.ingestion.subscriber

# Terminal 3: API server
uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 4 (optional): Dashboard
streamlit run app.py
```

### 10.3 Verification Checklist

| # | Check | How to Verify |
|---|---|---|
| 1 | Mosquitto is running | `docker ps` shows `iot-mqtt-broker` |
| 2 | Publisher is sending data | Terminal 1 shows `[timestamp] Published SEN-xxx ...` logs |
| 3 | Subscriber is receiving | Terminal 2 shows received message logs |
| 4 | SQLite has data | `sqlite3 data/telemetry.db "SELECT COUNT(*) FROM readings"` returns > 0 |
| 5 | API is serving | `curl http://localhost:8000/` returns `{"status": "healthy", ...}` |
| 6 | Telemetry endpoint works | `curl http://localhost:8000/telemetry?limit=5` returns readings |
| 7 | Anomalies exist | `curl http://localhost:8000/anomalies` returns flagged anomalies |
| 8 | LLM explanations present | Anomaly responses have non-null `llm_explanation` (requires valid API key) |
| 9 | Dashboard loads | Open `http://localhost:8501`, see metrics and charts |
| 10 | Tests pass | `pytest -v` shows all tests passing |

### 10.4 `requirements.txt`

```
paho-mqtt>=2.0.0,<3.0.0
pydantic>=2.5.0,<3.0.0
pydantic-settings>=2.1.0,<3.0.0
numpy>=1.26.0,<3.0.0
langchain>=0.3.0,<1.0.0
langchain-openai>=0.2.0,<1.0.0
fastapi>=0.115.0,<1.0.0
uvicorn[standard]>=0.30.0,<1.0.0
aiosqlite>=0.20.0,<1.0.0
streamlit>=1.38.0,<2.0.0
plotly>=5.22.0,<6.0.0
httpx>=0.27.0,<1.0.0
pytest>=8.0.0,<9.0.0
pytest-asyncio>=0.23.0,<1.0.0
```

---

## 11. Implementation Order

Implement files in this exact order. Each step depends only on previously completed steps.

| Phase | Files | Depends On |
|---|---|---|
| **Phase 1: Foundation** | `.env.example`, `.gitignore`, `pyproject.toml`, `requirements.txt`, `src/__init__.py`, `src/config.py` | Nothing |
| **Phase 2: Data Models** | `src/ingestion/__init__.py`, `src/ingestion/parser.py` | Phase 1 |
| **Phase 3: Infrastructure** | `mosquitto/mosquitto.conf`, `docker-compose.yml`, `src/storage/__init__.py`, `src/storage/timeseries.py` | Phase 2 |
| **Phase 4: Simulator** | `src/simulator/__init__.py`, `src/simulator/profiles.py`, `src/simulator/publisher.py` | Phase 2 |
| **Phase 5: Detection** | `src/detection/__init__.py`, `src/detection/statistical.py`, `src/detection/explainer.py` | Phase 2 |
| **Phase 6: Ingestion** | `src/ingestion/subscriber.py` | Phases 3, 4, 5 |
| **Phase 7: API** | `src/api/__init__.py`, `src/api/schemas.py`, `src/api/main.py`, `src/api/routes/__init__.py`, `src/api/routes/telemetry.py`, `src/api/routes/anomalies.py`, `src/api/routes/alerts.py` | Phases 3, 5 |
| **Phase 8: Dashboard** | `app.py` | Phase 7 |
| **Phase 9: Tests** | `tests/__init__.py`, `tests/conftest.py`, `tests/test_parser.py`, `tests/test_detection.py`, `tests/test_api.py` | Phases 2, 5, 7 |
| **Phase 10: README** | `README.md` | All phases |

---

## 12. Design Decisions Log

| Decision | Choice | Rationale |
|---|---|---|
| Python version | 3.11+ | `tomllib`, f-string improvements, `TaskGroup`, broad library support |
| MQTT vs HTTP polling | MQTT | Industry standard for IoT; reflects real satellite IoT architecture |
| paho-mqtt version | v2 | v1 is legacy; v2 has cleaner callback API (`CallbackAPIVersion.VERSION2`) |
| Subscriber sync vs async | Synchronous | paho-mqtt callbacks are sync; bridging to async adds complexity with no benefit at this throughput |
| FastAPI vs Flask | FastAPI | Native Pydantic integration, auto-generated OpenAPI docs, native async |
| SQLite vs PostgreSQL | SQLite | Zero-dependency, file-based, sufficient for demo throughput (~2 writes/sec) |
| WAL mode on SQLite | Enabled | Allows concurrent reader (FastAPI) and writer (subscriber) without locks |
| Two storage classes (sync + async) | Yes | Subscriber needs sync (paho callback thread), FastAPI needs async. Cleaner than bridging |
| Flat lat/lon vs tuple | Flat fields | Simpler SQLite storage, simpler JSON serialization, clearer schema |
| No GPS sensor type | Correct | GPS is device metadata (lat/lon on every reading), not a sensor value |
| LLM temperature | 0.3 | Low = consistent, factual alert messages. Not creative writing |
| LLM fallback on failure | Static string | Pipeline must never crash due to LLM API issues |
| Z-score threshold | 3.0 | Statistical standard: 99.7% of normal data falls within ±3σ |
| Rolling window size | 100 | ~8 min at 5s intervals; stable baseline, adapts to environmental shifts |
| Append after z-score calc | Yes | Prevents the outlier from inflating its own window's std |
| Severity classification | 4 levels | Maps naturally to operational urgency: low → monitor, critical → immediate action |
| No auth on Mosquitto | Dev only | Reduces setup friction; production would use managed IoT hub |
| Streamlit for dashboard | Yes | Rapid prototyping, Python-native, no frontend build tooling needed |
| CORS allow all | Dev only | Streamlit and any debug tool can access the API |

---

<p align="center">
  <sub>Implementation specification v1.0 — generated 2026-06-13</sub>
</p>

# 📡 iot-telemetry-analyzer

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white"/>
  <img src="https://img.shields.io/badge/FastAPI-REST_API-009688?style=flat-square&logo=fastapi"/>
  <img src="https://img.shields.io/badge/MQTT-paho--mqtt-660066?style=flat-square"/>
  <img src="https://img.shields.io/badge/LangChain-anomaly_explain-1C3C3C?style=flat-square&logo=langchain"/>
  <img src="https://img.shields.io/badge/Pydantic-v2-E92063?style=flat-square"/>
  <img src="https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?style=flat-square&logo=streamlit"/>
</p>

<p align="center">
  <b>AI-powered IoT telemetry pipeline with anomaly detection and REST API</b><br/>
  MQTT simulator · Statistical + LLM anomaly detection · FastAPI · Real-time dashboard
</p>

---

## Overview

`iot-telemetry-analyzer` simulates IoT sensor data from satellite-connected remote devices, detects anomalies using a two-layer approach (statistical thresholding + LLM explanation), and exposes results via a FastAPI REST endpoint.

## Key Features

**Two-layer anomaly detection** — Statistical z-score detection flags values beyond a rolling mean ± 3σ threshold. When flagged, an LLM generates a human-readable explanation.

**FastAPI REST endpoints** — The analysis results are exposed as a properly documented REST API with Pydantic request/response models.

**Realistic IoT simulation** — The MQTT publisher simulates realistic sensor behavior including seasonal drift, sensor degradation over time, and injected anomalies at configurable frequency.

## Installation

```bash
git clone https://github.com/YOUR_USERNAME/iot-telemetry-analyzer.git
cd iot-telemetry-analyzer

# Start MQTT broker
docker-compose up -d

# Create venv and install dependencies
python -m venv .venv
# source .venv/bin/activate (Linux/Mac) OR .venv\Scripts\activate (Windows)
pip install -r requirements.txt

# Configure environment
cp .env.example .env
```

Set your OpenRouter API key in the `.env` file.

## Usage

**Start the full pipeline in separate terminals:**

```bash
# Terminal 1: start data simulator
python -m src.simulator.publisher

# Terminal 2: start ingestion + detection
python -m src.ingestion.subscriber

# Terminal 3: start REST API
uvicorn src.api.main:app --reload

# Terminal 4: start Streamlit dashboard
streamlit run app.py
```

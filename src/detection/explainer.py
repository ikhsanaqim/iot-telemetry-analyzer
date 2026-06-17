"""
LLM-based anomaly explainer using LangChain + OpenRouter.
"""
import logging
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from src.config import settings
from src.ingestion.parser import AnomalyRecord

logger = logging.getLogger(__name__)

PROMPT_TEMPLATE = """You are an IoT telemetry analyst for satellite-connected remote sensors.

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

Keep the total response under 100 words."""


class AnomalyExplainer:
    def __init__(self):
        self.llm = ChatOpenAI(
            model=settings.openrouter_model,
            openai_api_key=settings.openrouter_api_key,
            openai_api_base=settings.openrouter_base_url,
            temperature=0.3,
            max_tokens=200
        )
        self.prompt = PromptTemplate.from_template(PROMPT_TEMPLATE)
        self.chain = self.prompt | self.llm | StrOutputParser()

    def explain(self, anomaly: AnomalyRecord) -> str:
        try:
            return self.chain.invoke({
                "device_id": anomaly.reading.device_id,
                "sensor_type": anomaly.reading.sensor_type,
                "value": anomaly.reading.value,
                "unit": anomaly.reading.unit,
                "latitude": anomaly.reading.latitude,
                "longitude": anomaly.reading.longitude,
                "timestamp": anomaly.reading.timestamp.isoformat(),
                "rolling_mean": anomaly.rolling_mean,
                "rolling_std": anomaly.rolling_std,
                "z_score": anomaly.z_score,
                "severity": anomaly.severity,
            })
        except Exception as e:
            logger.error(f"LLM explanation failed: {e}")
            return (
                f"Anomaly detected: {anomaly.reading.sensor_type} reading "
                f"{anomaly.reading.value}{anomaly.reading.unit} at device "
                f"{anomaly.reading.device_id} (z-score: {anomaly.z_score:.2f}). "
                f"LLM explanation unavailable."
            )

"""
Async MQTT subscriber that listens to iot/telemetry/# and processes messages
through the detection pipeline.

CLI usage:
    python -m src.ingestion.subscriber
"""
import logging
import paho.mqtt.client as mqtt

from src.config import settings
from src.ingestion.parser import parse_telemetry
from src.detection.statistical import StatisticalDetector
from src.detection.explainer import AnomalyExplainer
from src.storage.timeseries import TimeSeriesStore

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)

detector = StatisticalDetector()
explainer = AnomalyExplainer()
store = TimeSeriesStore(settings.sqlite_db_path)


def on_message(client, userdata, msg):
    raw_payload = msg.payload.decode("utf-8")
    reading = parse_telemetry(raw_payload)
    
    if not reading:
        return
    
    anomaly = detector.check(reading)
    
    if anomaly:
        logger.warning(f"⚠ ANOMALY DETECTED: {reading.device_id} {reading.sensor_type} z-score={anomaly.z_score:.2f}")
        explanation = explainer.explain(anomaly)
        anomaly.llm_explanation = explanation
        store.store_anomaly(anomaly)
    else:
        store.store_reading(reading)
        logger.info(f"Received normal reading: {reading.device_id} {reading.sensor_type}={reading.value:.2f}")


def main():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_message = on_message

    try:
        client.connect(settings.mqtt_broker_host, settings.mqtt_broker_port)
        client.subscribe(f"{settings.mqtt_topic_prefix}/#")
        logger.info(f"Connected to Mosquitto. Listening on {settings.mqtt_topic_prefix}/#")
        client.loop_forever()
    except KeyboardInterrupt:
        logger.info("Stopping subscriber...")
    except Exception as e:
        logger.error(f"Subscriber error: {e}")
    finally:
        store.close()
        client.disconnect()


if __name__ == "__main__":
    main()

"""
MQTT sensor data publisher. Simulates N devices, each producing readings
at a configurable interval. Publishes JSON to topic: iot/telemetry/{device_id}

CLI usage:
    python -m src.simulator.publisher
    python -m src.simulator.publisher --devices 20 --interval 3 --anomaly-rate 0.1
"""
import argparse
import time
import math
import random
import logging
from datetime import datetime, timezone
import paho.mqtt.client as mqtt

from src.config import settings
from src.simulator.profiles import PROFILES
from src.ingestion.parser import TelemetryReading

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description="IoT Telemetry Simulator")
    parser.add_argument("--devices", type=int, default=settings.simulator_num_devices,
                        help="Number of devices to simulate")
    parser.add_argument("--interval", type=int, default=settings.simulator_interval_seconds,
                        help="Publish interval in seconds")
    parser.add_argument("--anomaly-rate", type=float, default=settings.simulator_anomaly_rate,
                        help="Probability of an anomaly spike per tick")
    args = parser.parse_args()

    # Generate device configs
    device_configs = []
    sensor_types = list(PROFILES.keys())
    for i in range(1, args.devices + 1):
        device_id = f"SEN-{i:03d}"
        sensor_type = random.choice(sensor_types)
        # Random location in Kalimantan
        latitude = random.uniform(-6.0, -2.0)
        longitude = random.uniform(110.0, 117.0)
        device_configs.append({
            "device_id": device_id,
            "sensor_type": sensor_type,
            "latitude": latitude,
            "longitude": longitude,
            "profile": PROFILES[sensor_type]
        })

    # Initialize MQTT client using v2 API
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    try:
        client.connect(settings.mqtt_broker_host, settings.mqtt_broker_port)
    except Exception as e:
        logger.error(f"Failed to connect to Mosquitto: {e}")
        return

    client.loop_start()

    tick_counter = 0
    try:
        logger.info(f"Starting simulation with {args.devices} devices. Press Ctrl+C to stop.")
        while True:
            for config in device_configs:
                profile = config["profile"]
                
                # Compute normal value
                value = (
                    profile.base_value
                    + random.gauss(0, profile.noise_std)
                    + profile.drift_rate * tick_counter
                    + profile.seasonal_amplitude * math.sin(2 * math.pi * tick_counter / profile.seasonal_period_ticks)
                )

                anomaly_injected = False
                if random.random() < args.anomaly_rate:
                    value += profile.anomaly_spike_magnitude
                    anomaly_injected = True

                reading = TelemetryReading(
                    device_id=config["device_id"],
                    timestamp=datetime.now(timezone.utc),
                    sensor_type=config["sensor_type"],
                    value=value,
                    unit=profile.unit,
                    latitude=config["latitude"],
                    longitude=config["longitude"],
                    metadata={"firmware": "1.0.0", "simulation_tick": tick_counter}
                )

                topic = f"{settings.mqtt_topic_prefix}/{config['device_id']}"
                payload = reading.model_dump_json()
                client.publish(topic, payload, qos=1)

                log_msg = f"[{reading.timestamp.isoformat()}] Published {config['device_id']} {config['sensor_type']}={value:.2f} {profile.unit}"
                if anomaly_injected:
                    log_msg += " ⚠ ANOMALY INJECTED"
                logger.info(log_msg)

            tick_counter += 1
            time.sleep(args.interval)

    except KeyboardInterrupt:
        logger.info("Stopping simulator...")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()

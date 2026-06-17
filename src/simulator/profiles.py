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

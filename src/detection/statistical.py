"""
Statistical anomaly detector using z-score with per-device rolling windows.
"""
import numpy as np
from collections import deque
from typing import Optional
from src.ingestion.parser import TelemetryReading, AnomalyRecord


class StatisticalDetector:
    def __init__(self, window_size: int = 100):
        self.window_size = window_size
        self._windows: dict[str, deque[float]] = {}

    def check(self, reading: TelemetryReading) -> Optional[AnomalyRecord]:
        key = f"{reading.device_id}:{reading.sensor_type}"
        if key not in self._windows:
            self._windows[key] = deque(maxlen=self.window_size)
        
        window = self._windows[key]
        
        # Not enough data for statistics
        if len(window) < 10:
            window.append(reading.value)
            return None

        rolling_mean = float(np.mean(window))
        rolling_std = float(np.std(window))

        if rolling_std < 1e-9:
            rolling_std = 1e-9

        z_score = (reading.value - rolling_mean) / rolling_std

        # Append AFTER computing z-score so current value doesn't influence its own statistics
        window.append(reading.value)

        if abs(z_score) >= 3.0:
            severity = self._classify_severity(z_score)
            return AnomalyRecord(
                reading=reading,
                z_score=z_score,
                rolling_mean=rolling_mean,
                rolling_std=rolling_std,
                severity=severity,
            )
        
        return None

    @staticmethod
    def _classify_severity(z_score: float) -> str:
        abs_z = abs(z_score)
        if 3.0 <= abs_z < 4.0:
            return "low"
        elif 4.0 <= abs_z < 5.0:
            return "medium"
        elif 5.0 <= abs_z < 7.0:
            return "high"
        else:
            return "critical"

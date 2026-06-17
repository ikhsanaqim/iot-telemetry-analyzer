from src.detection.statistical import StatisticalDetector
from src.ingestion.parser import TelemetryReading
from datetime import datetime, timezone

def create_reading(device_id: str, value: float) -> TelemetryReading:
    return TelemetryReading(
        device_id=device_id,
        timestamp=datetime.now(timezone.utc),
        sensor_type="temperature",
        value=value,
        unit="°C",
    )

def test_not_enough_data():
    detector = StatisticalDetector(window_size=100)
    for _ in range(9):
        reading = create_reading("SEN-001", 25.0)
        assert detector.check(reading) is None

def test_normal_reading_not_flagged():
    detector = StatisticalDetector(window_size=100)
    for _ in range(50):
        detector.check(create_reading("SEN-001", 25.0))
    reading = create_reading("SEN-001", 26.0)
    assert detector.check(reading) is None

def test_anomaly_detected():
    detector = StatisticalDetector(window_size=100)
    for _ in range(50):
        detector.check(create_reading("SEN-001", 25.0))
    # Standard deviation will be very small, so 50.0 is a huge anomaly
    reading = create_reading("SEN-001", 50.0)
    anomaly = detector.check(reading)
    assert anomaly is not None
    assert anomaly.z_score > 3.0

def test_severity_classification():
    assert StatisticalDetector._classify_severity(3.5) == "low"
    assert StatisticalDetector._classify_severity(-4.5) == "medium"
    assert StatisticalDetector._classify_severity(6.0) == "high"
    assert StatisticalDetector._classify_severity(-8.0) == "critical"

def test_separate_windows_per_device():
    detector = StatisticalDetector(window_size=100)
    for _ in range(50):
        detector.check(create_reading("SEN-001", 25.0))
        detector.check(create_reading("SEN-002", 50.0))
    
    # 50.0 is normal for SEN-002
    assert detector.check(create_reading("SEN-002", 50.0)) is None
    
    # 50.0 is an anomaly for SEN-001
    anomaly = detector.check(create_reading("SEN-001", 50.0))
    assert anomaly is not None

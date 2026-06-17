from src.ingestion.parser import parse_telemetry

def test_valid_json_parses():
    valid_json = '{"device_id": "SEN-001", "timestamp": "2026-06-13T00:00:00Z", "sensor_type": "temperature", "value": 28.5, "unit": "°C"}'
    reading = parse_telemetry(valid_json)
    assert reading is not None
    assert reading.device_id == "SEN-001"
    assert reading.value == 28.5

def test_invalid_json_returns_none():
    invalid_json = '{"device_id": "SEN-001", "timestamp": '
    reading = parse_telemetry(invalid_json)
    assert reading is None

def test_missing_required_field_returns_none():
    missing_field_json = '{"timestamp": "2026-06-13T00:00:00Z", "sensor_type": "temperature", "value": 28.5, "unit": "°C"}'
    reading = parse_telemetry(missing_field_json)
    assert reading is None

def test_invalid_sensor_type_returns_none():
    invalid_sensor_type = '{"device_id": "SEN-001", "timestamp": "2026-06-13T00:00:00Z", "sensor_type": "invalid_type", "value": 28.5, "unit": "°C"}'
    reading = parse_telemetry(invalid_sensor_type)
    assert reading is None

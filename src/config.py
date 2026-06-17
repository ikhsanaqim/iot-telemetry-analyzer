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

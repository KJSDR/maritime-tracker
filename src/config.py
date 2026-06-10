from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    redis_url: str = "redis://localhost:6379/0"
    ais_stream_api_key: str = ""
    celery_broker_url: str = "redis://localhost:6379/1"
    batch_write_interval_ms: int = 500
    dark_vessel_threshold_minutes: int = 30
    speed_anomaly_threshold_knots: float = 15.0
    log_level: str = "INFO"


settings = Settings()

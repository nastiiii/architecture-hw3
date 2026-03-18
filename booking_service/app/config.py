from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class BookingSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(alias="BOOKING_DATABASE_URL")
    http_bind: str = Field(alias="BOOKING_HTTP_BIND", default="0.0.0.0")
    http_port: int = Field(alias="BOOKING_HTTP_PORT", default=8000)
    grpc_target: str = Field(alias="FLIGHT_GRPC_TARGET", default="flight-service:50051")
    grpc_api_key: str = Field(alias="FLIGHT_GRPC_API_KEY")
    grpc_timeout_seconds: float = Field(alias="FLIGHT_GRPC_TIMEOUT_SECONDS", default=2.0)
    retry_max_attempts: int = Field(alias="FLIGHT_RETRY_MAX_ATTEMPTS", default=3)
    retry_backoff_ms: int = Field(alias="FLIGHT_RETRY_BACKOFF_MS", default=100)
    cb_failure_threshold: int = Field(alias="CIRCUIT_BREAKER_FAILURE_THRESHOLD", default=5)
    cb_window_size: int = Field(alias="CIRCUIT_BREAKER_WINDOW_SIZE", default=5)
    cb_open_timeout_seconds: int = Field(alias="CIRCUIT_BREAKER_OPEN_TIMEOUT_SECONDS", default=15)


settings = BookingSettings()


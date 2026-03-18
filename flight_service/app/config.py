from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class FlightSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(alias="FLIGHT_DATABASE_URL")
    grpc_bind: str = Field(alias="FLIGHT_GRPC_BIND", default="0.0.0.0:50051")
    auth_api_key: str = Field(alias="FLIGHT_AUTH_API_KEY")
    redis_sentinels: str = Field(alias="REDIS_SENTINELS", default="redis-sentinel:26379")
    redis_master_name: str = Field(alias="REDIS_MASTER_NAME", default="flightmaster")
    redis_db: int = Field(alias="REDIS_DB", default=0)
    cache_ttl_seconds: int = Field(alias="FLIGHT_CACHE_TTL_SECONDS", default=300)
    search_cache_ttl_seconds: int = Field(alias="FLIGHT_SEARCH_CACHE_TTL_SECONDS", default=300)

    @property
    def parsed_sentinels(self) -> list[tuple[str, int]]:
        nodes: list[tuple[str, int]] = []
        for item in self.redis_sentinels.split(","):
            host, port = item.strip().split(":")
            nodes.append((host, int(port)))
        return nodes


settings = FlightSettings()


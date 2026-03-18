import json
import logging
from datetime import date
from decimal import Decimal

from redis.sentinel import Sentinel

from flight_service.app.config import settings
from flight_service.app.models import Flight


logger = logging.getLogger(__name__)


class FlightCache:
    def __init__(self) -> None:
        sentinel = Sentinel(settings.parsed_sentinels, socket_timeout=0.5)
        self.redis = sentinel.master_for(settings.redis_master_name, db=settings.redis_db, decode_responses=True)
        self.flight_ttl = settings.cache_ttl_seconds
        self.search_ttl = settings.search_cache_ttl_seconds

    def _serialize_flight(self, flight: Flight) -> dict[str, str | int]:
        return {
            "id": str(flight.id),
            "flight_number": flight.flight_number,
            "airline_code": flight.airline_code,
            "origin": flight.origin,
            "destination": flight.destination,
            "departure_time": flight.departure_time.isoformat(),
            "arrival_time": flight.arrival_time.isoformat(),
            "total_seats": flight.total_seats,
            "available_seats": flight.available_seats,
            "price": str(flight.price),
            "status": flight.status.value,
        }

    def get_flight(self, flight_id: str) -> dict | None:
        key = f"flight:{flight_id}"
        value = self.redis.get(key)
        if value:
            logger.info("cache hit for %s", key)
            return json.loads(value)
        logger.info("cache miss for %s", key)
        return None

    def set_flight(self, flight: Flight) -> None:
        key = f"flight:{flight.id}"
        self.redis.setex(key, self.flight_ttl, json.dumps(self._serialize_flight(flight)))

    def get_search(self, origin: str, destination: str, departure_date: date | None) -> list[dict] | None:
        version = self.redis.get("search:version") or "1"
        date_part = departure_date.isoformat() if departure_date else "any"
        key = f"search:v{version}:{origin}:{destination}:{date_part}"
        value = self.redis.get(key)
        if value:
            logger.info("cache hit for %s", key)
            return json.loads(value)
        logger.info("cache miss for %s", key)
        return None

    def set_search(self, origin: str, destination: str, departure_date: date | None, flights: list[Flight]) -> None:
        version = self.redis.get("search:version") or "1"
        date_part = departure_date.isoformat() if departure_date else "any"
        key = f"search:v{version}:{origin}:{destination}:{date_part}"
        serialized = [self._serialize_flight(flight) for flight in flights]
        self.redis.setex(key, self.search_ttl, json.dumps(serialized))

    def invalidate_after_mutation(self, flight_id: str) -> None:
        self.redis.delete(f"flight:{flight_id}")
        self.redis.incr("search:version")


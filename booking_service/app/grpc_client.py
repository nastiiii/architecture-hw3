from datetime import timezone
from decimal import Decimal

import flight_pb2
import flight_pb2_grpc
import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from booking_service.app.circuit_breaker import CircuitBreaker
from booking_service.app.config import settings
from booking_service.app.interceptors import AuthInterceptor, CircuitBreakerInterceptor, RetryInterceptor


class ServiceUnavailableError(Exception):
    pass


class FlightClient:
    def __init__(self) -> None:
        circuit_breaker = CircuitBreaker(
            failure_threshold=settings.cb_failure_threshold,
            window_size=settings.cb_window_size,
            open_timeout_seconds=settings.cb_open_timeout_seconds,
        )
        channel = grpc.intercept_channel(
            grpc.insecure_channel(settings.grpc_target),
            CircuitBreakerInterceptor(circuit_breaker),
            RetryInterceptor(settings.retry_max_attempts, settings.retry_backoff_ms),
            AuthInterceptor(settings.grpc_api_key),
        )
        self.stub = flight_pb2_grpc.FlightServiceStub(channel)

    def search_flights(self, origin: str, destination: str, departure_date=None):
        request = flight_pb2.SearchFlightsRequest(origin=origin, destination=destination)
        if departure_date:
            ts = Timestamp()
            ts.FromDatetime(departure_date.replace(tzinfo=timezone.utc))
            request.departure_date.CopyFrom(ts)
        return self.stub.SearchFlights(request, timeout=settings.grpc_timeout_seconds)

    def get_flight(self, flight_id: str):
        return self.stub.GetFlight(
            flight_pb2.GetFlightRequest(flight_id=flight_id),
            timeout=settings.grpc_timeout_seconds,
        )

    def reserve_seats(self, booking_id: str, flight_id: str, seat_count: int):
        return self.stub.ReserveSeats(
            flight_pb2.ReserveSeatsRequest(
                booking_id=booking_id,
                flight_id=flight_id,
                seat_count=seat_count,
            ),
            timeout=settings.grpc_timeout_seconds,
        )

    def release_reservation(self, booking_id: str):
        return self.stub.ReleaseReservation(
            flight_pb2.ReleaseReservationRequest(booking_id=booking_id),
            timeout=settings.grpc_timeout_seconds,
        )

    @staticmethod
    def grpc_flight_to_dict(message) -> dict:
        return {
            "id": message.id,
            "flight_number": message.flight_number,
            "airline_code": message.airline_code,
            "origin": message.origin,
            "destination": message.destination,
            "departure_time": message.departure_time.ToDatetime().astimezone(timezone.utc),
            "arrival_time": message.arrival_time.ToDatetime().astimezone(timezone.utc),
            "total_seats": message.total_seats,
            "available_seats": message.available_seats,
            "price": Decimal(message.price),
            "status": flight_pb2.FlightStatus.Name(message.status).replace("FLIGHT_STATUS_", ""),
        }

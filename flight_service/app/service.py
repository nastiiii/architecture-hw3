import logging
import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal

import grpc
import flight_pb2
import flight_pb2_grpc
from google.protobuf.timestamp_pb2 import Timestamp
from sqlalchemy import select

from flight_service.app.cache import FlightCache
from flight_service.app.db import SessionLocal
from flight_service.app.models import Flight, FlightStatus, ReservationStatus, SeatReservation


logger = logging.getLogger(__name__)


GRPC_FLIGHT_STATUS = {
    FlightStatus.SCHEDULED: flight_pb2.FLIGHT_STATUS_SCHEDULED,
    FlightStatus.DEPARTED: flight_pb2.FLIGHT_STATUS_DEPARTED,
    FlightStatus.CANCELLED: flight_pb2.FLIGHT_STATUS_CANCELLED,
    FlightStatus.COMPLETED: flight_pb2.FLIGHT_STATUS_COMPLETED,
}

GRPC_RESERVATION_STATUS = {
    ReservationStatus.ACTIVE: flight_pb2.RESERVATION_STATUS_ACTIVE,
    ReservationStatus.RELEASED: flight_pb2.RESERVATION_STATUS_RELEASED,
    ReservationStatus.EXPIRED: flight_pb2.RESERVATION_STATUS_EXPIRED,
}


def to_timestamp(value: datetime) -> Timestamp:
    ts = Timestamp()
    ts.FromDatetime(value.astimezone(timezone.utc))
    return ts


def to_proto_flight(flight: Flight | dict) -> flight_pb2.Flight:
    if isinstance(flight, dict):
        status = getattr(flight_pb2, f"FLIGHT_STATUS_{flight['status']}")
        departure = Timestamp()
        departure.FromDatetime(datetime.fromisoformat(flight["departure_time"]).astimezone(timezone.utc))
        arrival = Timestamp()
        arrival.FromDatetime(datetime.fromisoformat(flight["arrival_time"]).astimezone(timezone.utc))
        return flight_pb2.Flight(
            id=flight["id"],
            flight_number=flight["flight_number"],
            airline_code=flight["airline_code"],
            origin=flight["origin"],
            destination=flight["destination"],
            departure_time=departure,
            arrival_time=arrival,
            total_seats=flight["total_seats"],
            available_seats=flight["available_seats"],
            price=flight["price"],
            status=status,
        )
    return flight_pb2.Flight(
        id=str(flight.id),
        flight_number=flight.flight_number,
        airline_code=flight.airline_code,
        origin=flight.origin,
        destination=flight.destination,
        departure_time=to_timestamp(flight.departure_time),
        arrival_time=to_timestamp(flight.arrival_time),
        total_seats=flight.total_seats,
        available_seats=flight.available_seats,
        price=str(flight.price),
        status=GRPC_FLIGHT_STATUS[flight.status],
    )


class FlightService(flight_pb2_grpc.FlightServiceServicer):
    def __init__(self) -> None:
        self.cache = FlightCache()

    def SearchFlights(self, request, context):
        departure_date: date | None = None
        if request.HasField("departure_date"):
            departure_date = request.departure_date.ToDatetime().date()

        cached = self.cache.get_search(request.origin, request.destination, departure_date)
        if cached is not None:
            return flight_pb2.SearchFlightsResponse(flights=[to_proto_flight(item) for item in cached])

        with SessionLocal() as session:
            stmt = select(Flight).where(
                Flight.origin == request.origin,
                Flight.destination == request.destination,
                Flight.status == FlightStatus.SCHEDULED,
            )
            if departure_date:
                start_of_day = datetime.combine(departure_date, time.min, tzinfo=timezone.utc)
                end_of_day = datetime.combine(departure_date, time.max, tzinfo=timezone.utc)
                stmt = stmt.where(Flight.departure_time.between(start_of_day, end_of_day))
            flights = list(session.scalars(stmt.order_by(Flight.departure_time)))
            self.cache.set_search(request.origin, request.destination, departure_date, flights)
            return flight_pb2.SearchFlightsResponse(flights=[to_proto_flight(flight) for flight in flights])

    def GetFlight(self, request, context):
        try:
            flight_uuid = uuid.UUID(request.flight_id)
        except ValueError:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid flight_id")

        cached = self.cache.get_flight(request.flight_id)
        if cached is not None:
            return flight_pb2.GetFlightResponse(flight=to_proto_flight(cached))

        with SessionLocal() as session:
            flight = session.get(Flight, flight_uuid)
            if not flight:
                context.abort(grpc.StatusCode.NOT_FOUND, "flight not found")
            self.cache.set_flight(flight)
            return flight_pb2.GetFlightResponse(flight=to_proto_flight(flight))

    def ReserveSeats(self, request, context):
        if request.seat_count <= 0:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "seat_count must be positive")

        try:
            booking_id = uuid.UUID(request.booking_id)
            flight_id = uuid.UUID(request.flight_id)
        except ValueError:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid booking_id or flight_id")

        with SessionLocal() as session, session.begin():
            existing = session.scalar(
                select(SeatReservation).where(SeatReservation.booking_id == booking_id)
            )
            if existing:
                if existing.flight_id != flight_id or existing.seat_count != request.seat_count:
                    context.abort(grpc.StatusCode.FAILED_PRECONDITION, "booking_id already used with different reservation payload")
                if existing.status == ReservationStatus.ACTIVE:
                    return flight_pb2.ReserveSeatsResponse(
                        reservation_id=str(existing.id),
                        status=GRPC_RESERVATION_STATUS[existing.status],
                        reserved_seats=existing.seat_count,
                        remaining_seats=existing.flight.available_seats,
                    )
                context.abort(grpc.StatusCode.FAILED_PRECONDITION, "reservation already exists in non-active state")

            flight = session.scalar(select(Flight).where(Flight.id == flight_id).with_for_update())
            if not flight:
                context.abort(grpc.StatusCode.NOT_FOUND, "flight not found")
            if flight.status != FlightStatus.SCHEDULED:
                context.abort(grpc.StatusCode.FAILED_PRECONDITION, "flight is not open for reservation")
            if flight.available_seats < request.seat_count:
                context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, "not enough available seats")

            flight.available_seats -= request.seat_count
            reservation = SeatReservation(
                flight_id=flight.id,
                booking_id=booking_id,
                seat_count=request.seat_count,
                status=ReservationStatus.ACTIVE,
            )
            session.add(reservation)
            session.flush()
            remaining = flight.available_seats

        self.cache.invalidate_after_mutation(str(flight_id))
        return flight_pb2.ReserveSeatsResponse(
            reservation_id=str(reservation.id),
            status=flight_pb2.RESERVATION_STATUS_ACTIVE,
            reserved_seats=reservation.seat_count,
            remaining_seats=remaining,
        )

    def ReleaseReservation(self, request, context):
        try:
            booking_id = uuid.UUID(request.booking_id)
        except ValueError:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid booking_id")

        with SessionLocal() as session, session.begin():
            reservation = session.scalar(
                select(SeatReservation).where(SeatReservation.booking_id == booking_id)
            )
            if not reservation:
                context.abort(grpc.StatusCode.NOT_FOUND, "reservation not found")
            flight = session.scalar(select(Flight).where(Flight.id == reservation.flight_id).with_for_update())
            if reservation.status == ReservationStatus.RELEASED:
                return flight_pb2.ReleaseReservationResponse(
                    reservation_id=str(reservation.id),
                    status=flight_pb2.RESERVATION_STATUS_RELEASED,
                    released_seats=reservation.seat_count,
                    remaining_seats=flight.available_seats,
                )
            if reservation.status != ReservationStatus.ACTIVE:
                context.abort(grpc.StatusCode.FAILED_PRECONDITION, "reservation is not active")

            flight.available_seats += reservation.seat_count
            reservation.status = ReservationStatus.RELEASED
            released = reservation.seat_count
            remaining = flight.available_seats
            flight_id = str(flight.id)

        self.cache.invalidate_after_mutation(flight_id)
        return flight_pb2.ReleaseReservationResponse(
            reservation_id=str(reservation.id),
            status=flight_pb2.RESERVATION_STATUS_RELEASED,
            released_seats=released,
            remaining_seats=remaining,
        )

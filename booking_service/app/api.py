import logging
import uuid
from decimal import Decimal
from datetime import datetime

import grpc
from fastapi import Depends, FastAPI, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from booking_service.app.db import SessionLocal
from booking_service.app.grpc_client import FlightClient
from booking_service.app.models import Booking, BookingStatus
from booking_service.app.schemas import BookingResponse, CreateBookingRequest, FlightResponse


logger = logging.getLogger(__name__)
app = FastAPI(title="Booking Service")
flight_client = FlightClient()


def get_db():
    with SessionLocal() as session:
        yield session


def map_grpc_error(exc: grpc.RpcError) -> HTTPException:
    mapping = {
        grpc.StatusCode.NOT_FOUND: HTTPException(status_code=404, detail=exc.details()),
        grpc.StatusCode.RESOURCE_EXHAUSTED: HTTPException(status_code=409, detail=exc.details()),
        grpc.StatusCode.INVALID_ARGUMENT: HTTPException(status_code=400, detail=exc.details()),
        grpc.StatusCode.UNAUTHENTICATED: HTTPException(status_code=401, detail=exc.details()),
        grpc.StatusCode.UNAVAILABLE: HTTPException(status_code=503, detail="Flight service unavailable"),
        grpc.StatusCode.DEADLINE_EXCEEDED: HTTPException(status_code=504, detail="Flight service timeout"),
        grpc.StatusCode.FAILED_PRECONDITION: HTTPException(status_code=409, detail=exc.details()),
    }
    return mapping.get(exc.code(), HTTPException(status_code=502, detail=exc.details() or "Upstream gRPC error"))


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/flights")
def search_flights(
    origin: str = Query(..., min_length=3, max_length=3),
    destination: str = Query(..., min_length=3, max_length=3),
    date: str | None = None,
):
    try:
        departure_date = None
        if date:
            departure_date = datetime.fromisoformat(date)
        response = flight_client.search_flights(origin=origin.upper(), destination=destination.upper(), departure_date=departure_date)
        return [FlightResponse(**flight_client.grpc_flight_to_dict(flight)) for flight in response.flights]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid date format, use YYYY-MM-DD") from exc
    except grpc.RpcError as exc:
        raise map_grpc_error(exc) from exc


@app.get("/flights/{flight_id}")
def get_flight(flight_id: str):
    try:
        response = flight_client.get_flight(flight_id)
        return FlightResponse(**flight_client.grpc_flight_to_dict(response.flight))
    except grpc.RpcError as exc:
        raise map_grpc_error(exc) from exc


@app.post("/bookings", response_model=BookingResponse, status_code=201)
def create_booking(payload: CreateBookingRequest, db: Session = Depends(get_db)):
    booking_id = uuid.uuid4()
    try:
        flight_response = flight_client.get_flight(str(payload.flight_id))
        flight = flight_client.grpc_flight_to_dict(flight_response.flight)
        flight_client.reserve_seats(str(booking_id), str(payload.flight_id), payload.seat_count)
    except grpc.RpcError as exc:
        raise map_grpc_error(exc) from exc

    total_price = Decimal(flight["price"]) * payload.seat_count
    booking = Booking(
        id=booking_id,
        user_id=payload.user_id,
        flight_id=payload.flight_id,
        passenger_name=payload.passenger_name,
        passenger_email=payload.passenger_email,
        seat_count=payload.seat_count,
        total_price=total_price,
        status=BookingStatus.CONFIRMED,
    )
    try:
        db.add(booking)
        db.commit()
        db.refresh(booking)
    except Exception as exc:
        db.rollback()
        try:
            flight_client.release_reservation(str(booking_id))
        except grpc.RpcError as release_exc:
            logger.error("failed to compensate reservation for booking %s: %s", booking_id, release_exc)
        raise HTTPException(status_code=500, detail="Failed to persist booking") from exc
    return BookingResponse.from_model(booking)


@app.get("/bookings/{booking_id}", response_model=BookingResponse)
def get_booking(booking_id: uuid.UUID, db: Session = Depends(get_db)):
    booking = db.get(Booking, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    return BookingResponse.from_model(booking)


@app.get("/bookings", response_model=list[BookingResponse])
def list_bookings(user_id: str, db: Session = Depends(get_db)):
    bookings = list(db.scalars(select(Booking).where(Booking.user_id == user_id).order_by(Booking.created_at.desc())))
    return [BookingResponse.from_model(item) for item in bookings]


@app.post("/bookings/{booking_id}/cancel", response_model=BookingResponse)
def cancel_booking(booking_id: uuid.UUID, db: Session = Depends(get_db)):
    booking = db.get(Booking, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.status != BookingStatus.CONFIRMED:
        raise HTTPException(status_code=409, detail="Booking is not in CONFIRMED status")

    try:
        flight_client.release_reservation(str(booking.id))
    except grpc.RpcError as exc:
        raise map_grpc_error(exc) from exc

    booking.status = BookingStatus.CANCELLED
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return BookingResponse.from_model(booking)

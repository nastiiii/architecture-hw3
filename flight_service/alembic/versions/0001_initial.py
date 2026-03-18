"""initial flight schema"""

import uuid
from datetime import datetime, timezone
from decimal import Decimal

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


flight_status = postgresql.ENUM(
    "SCHEDULED",
    "DEPARTED",
    "CANCELLED",
    "COMPLETED",
    name="flight_status",
    create_type=False,
)
reservation_status = postgresql.ENUM(
    "ACTIVE",
    "RELEASED",
    "EXPIRED",
    name="reservation_status",
    create_type=False,
)


def upgrade() -> None:
    flight_status.create(op.get_bind(), checkfirst=True)
    reservation_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "flights",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("flight_number", sa.String(length=16), nullable=False),
        sa.Column("airline_code", sa.String(length=8), nullable=False),
        sa.Column("origin", sa.String(length=3), nullable=False),
        sa.Column("destination", sa.String(length=3), nullable=False),
        sa.Column("departure_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("arrival_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("total_seats", sa.Integer(), nullable=False),
        sa.Column("available_seats", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("status", flight_status, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("total_seats > 0", name="ck_flights_total_seats_positive"),
        sa.CheckConstraint("available_seats >= 0", name="ck_flights_available_seats_non_negative"),
        sa.CheckConstraint("available_seats <= total_seats", name="ck_flights_available_seats_lte_total"),
        sa.CheckConstraint("price > 0", name="ck_flights_price_positive"),
        sa.UniqueConstraint("flight_number", "departure_time", name="uq_flights_number_departure_time"),
    )
    op.create_index("ix_flights_route_departure", "flights", ["origin", "destination", "departure_time"])

    op.create_table(
        "seat_reservations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("flight_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("flights.id"), nullable=False),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("seat_count", sa.Integer(), nullable=False),
        sa.Column("status", reservation_status, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("seat_count > 0", name="ck_seat_reservations_count_positive"),
        sa.UniqueConstraint("booking_id", name="uq_seat_reservations_booking_id"),
    )

    op.bulk_insert(
        sa.table(
            "flights",
            sa.column("id", postgresql.UUID(as_uuid=True)),
            sa.column("flight_number", sa.String()),
            sa.column("airline_code", sa.String()),
            sa.column("origin", sa.String()),
            sa.column("destination", sa.String()),
            sa.column("departure_time", sa.DateTime(timezone=True)),
            sa.column("arrival_time", sa.DateTime(timezone=True)),
            sa.column("total_seats", sa.Integer()),
            sa.column("available_seats", sa.Integer()),
            sa.column("price", sa.Numeric()),
            sa.column("status", flight_status),
            sa.column("created_at", sa.DateTime(timezone=True)),
            sa.column("updated_at", sa.DateTime(timezone=True)),
        ),
        [
            {
                "id": uuid.UUID("11111111-1111-1111-1111-111111111111"),
                "flight_number": "SU1001",
                "airline_code": "SU",
                "origin": "SVO",
                "destination": "LED",
                "departure_time": datetime(2026, 4, 1, 8, 0, tzinfo=timezone.utc),
                "arrival_time": datetime(2026, 4, 1, 9, 30, tzinfo=timezone.utc),
                "total_seats": 120,
                "available_seats": 120,
                "price": Decimal("5500.00"),
                "status": "SCHEDULED",
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            },
            {
                "id": uuid.UUID("22222222-2222-2222-2222-222222222222"),
                "flight_number": "DP2002",
                "airline_code": "DP",
                "origin": "SVO",
                "destination": "LED",
                "departure_time": datetime(2026, 4, 1, 13, 0, tzinfo=timezone.utc),
                "arrival_time": datetime(2026, 4, 1, 14, 20, tzinfo=timezone.utc),
                "total_seats": 90,
                "available_seats": 90,
                "price": Decimal("4900.00"),
                "status": "SCHEDULED",
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            },
        ],
    )


def downgrade() -> None:
    op.drop_table("seat_reservations")
    op.drop_index("ix_flights_route_departure", table_name="flights")
    op.drop_table("flights")
    reservation_status.drop(op.get_bind(), checkfirst=True)
    flight_status.drop(op.get_bind(), checkfirst=True)

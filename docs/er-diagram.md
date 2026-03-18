# ER Diagram

```mermaid
erDiagram
    FLIGHTS {
        uuid id PK
        varchar flight_number
        varchar airline_code
        char origin
        char destination
        timestamptz departure_time
        timestamptz arrival_time
        integer total_seats
        integer available_seats
        numeric price
        varchar status
        timestamptz created_at
        timestamptz updated_at
    }

    SEAT_RESERVATIONS {
        uuid id PK
        uuid flight_id FK
        uuid booking_id UK
        integer seat_count
        varchar status
        timestamptz created_at
        timestamptz updated_at
    }

    BOOKINGS {
        uuid id PK
        varchar user_id
        uuid flight_id
        varchar passenger_name
        varchar passenger_email
        integer seat_count
        numeric total_price
        varchar status
        timestamptz created_at
        timestamptz updated_at
    }

    FLIGHTS ||--o{ SEAT_RESERVATIONS : contains
```

3NF соблюдается так:

- `Flight` хранит только атрибуты конкретного рейса, без пассажирских или booking-данных.
- `SeatReservation` хранит только факт резервации мест по `booking_id` и `flight_id`.
- `Booking` хранит снимок клиентского бронирования и зафиксированную стоимость на момент покупки.
- Транзитивные зависимости вынесены: например, цена рейса не дублируется в `SeatReservation`, а статус бронирования не хранится в `Flight`.

Ограничения целостности:

- `total_seats > 0`
- `available_seats >= 0`
- `available_seats <= total_seats`
- `price > 0`
- `seat_count > 0`
- `passenger_email` not null
- `(flight_number, departure_time::date)` уникальны на уровне бизнес-правила через составной уникальный индекс по `flight_number` и `date(departure_time)`
- `booking_id` уникален в `seat_reservations`, чтобы один booking имел ровно одну резервацию


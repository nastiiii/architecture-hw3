# Flight Booking: gRPC + Redis

- `Booking Service` на FastAPI + PostgreSQL
- `Flight Service` на gRPC + PostgreSQL
- межсервисный вызов по gRPC с API key auth
- retry с exponential backoff
- circuit breaker на стороне Booking Service через gRPC interceptor
- Redis Sentinel для отказоустойчивого кэширования во Flight Service
- автоматические миграции Alembic при старте контейнеров

## Запуск

```bash
docker-compose up --build
```

После запуска:

- REST API Booking Service: `http://localhost:8000`
- gRPC Flight Service: `localhost:50051`

## Основные эндпоинты

- `GET /flights?origin=SVO&destination=LED&date=2026-04-01`
- `GET /flights/{id}`
- `POST /bookings`
- `GET /bookings/{id}`
- `GET /bookings?user_id=...`
- `POST /bookings/{id}/cancel`
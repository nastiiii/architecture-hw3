#!/bin/sh
set -e

python /app/scripts/generate_proto.py
alembic -c /app/flight_service/alembic.ini upgrade head
python -m flight_service.app.main


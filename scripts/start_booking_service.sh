#!/bin/sh
set -e

python /app/scripts/generate_proto.py
alembic -c /app/booking_service/alembic.ini upgrade head
python -m booking_service.app.main


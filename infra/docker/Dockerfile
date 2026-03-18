FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN python /app/scripts/generate_proto.py
RUN chmod +x /app/scripts/start_booking_service.sh /app/scripts/start_flight_service.sh

CMD ["sh", "-c", "if [ \"$SERVICE_MODE\" = \"flight\" ]; then /app/scripts/start_flight_service.sh; else /app/scripts/start_booking_service.sh; fi"]


import logging

import uvicorn

from booking_service.app.api import app
from booking_service.app.config import settings


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [booking-service] %(message)s")


if __name__ == "__main__":
    uvicorn.run(app, host=settings.http_bind, port=settings.http_port)


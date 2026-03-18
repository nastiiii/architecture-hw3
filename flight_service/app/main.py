import logging
from concurrent import futures

import grpc
import flight_pb2_grpc

from flight_service.app.auth import ApiKeyServerInterceptor
from flight_service.app.config import settings
from flight_service.app.service import FlightService


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [flight-service] %(message)s")


def serve() -> None:
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10),
        interceptors=[ApiKeyServerInterceptor()],
    )
    flight_pb2_grpc.add_FlightServiceServicer_to_server(FlightService(), server)
    server.add_insecure_port(settings.grpc_bind)
    server.start()
    logging.info("flight service listening on %s", settings.grpc_bind)
    server.wait_for_termination()


if __name__ == "__main__":
    serve()

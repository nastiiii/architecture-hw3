import logging
import threading
import time
from collections import deque


logger = logging.getLogger(__name__)


class CircuitOpenError(Exception):
    pass


class CircuitBreaker:
    def __init__(self, failure_threshold: int, window_size: int, open_timeout_seconds: int) -> None:
        self.failure_threshold = failure_threshold
        self.window_size = window_size
        self.open_timeout_seconds = open_timeout_seconds
        self.state = "CLOSED"
        self._opened_at = 0.0
        self._window: deque[bool] = deque(maxlen=window_size)
        self._half_open_in_flight = False
        self._lock = threading.Lock()

    def before_call(self) -> None:
        with self._lock:
            now = time.monotonic()
            if self.state == "OPEN":
                if now - self._opened_at >= self.open_timeout_seconds:
                    self.state = "HALF_OPEN"
                    self._half_open_in_flight = False
                    logger.warning("circuit transition OPEN -> HALF_OPEN")
                else:
                    raise CircuitOpenError("flight service is temporarily unavailable")

            if self.state == "HALF_OPEN":
                if self._half_open_in_flight:
                    raise CircuitOpenError("flight service is temporarily unavailable")
                self._half_open_in_flight = True

    def on_success(self) -> None:
        with self._lock:
            self._window.append(True)
            if self.state == "HALF_OPEN":
                logger.warning("circuit transition HALF_OPEN -> CLOSED")
                self.state = "CLOSED"
                self._half_open_in_flight = False
                self._window.clear()
            elif self.state == "CLOSED":
                self._trim_window()

    def on_failure(self) -> None:
        with self._lock:
            self._window.append(False)
            if self.state == "HALF_OPEN":
                self.state = "OPEN"
                self._opened_at = time.monotonic()
                self._half_open_in_flight = False
                logger.warning("circuit transition HALF_OPEN -> OPEN")
                return

            self._trim_window()
            failures = sum(not item for item in self._window)
            if self.state == "CLOSED" and failures >= self.failure_threshold:
                self.state = "OPEN"
                self._opened_at = time.monotonic()
                logger.warning("circuit transition CLOSED -> OPEN")

    def _trim_window(self) -> None:
        while len(self._window) > self.window_size:
            self._window.popleft()


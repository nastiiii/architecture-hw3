import time

import grpc

from booking_service.app.circuit_breaker import CircuitBreaker, CircuitOpenError


RETRYABLE_CODES = {grpc.StatusCode.UNAVAILABLE, grpc.StatusCode.DEADLINE_EXCEEDED}
CIRCUIT_BREAKER_CODES = {grpc.StatusCode.UNAVAILABLE, grpc.StatusCode.DEADLINE_EXCEEDED}


class AuthInterceptor(grpc.UnaryUnaryClientInterceptor):
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def intercept_unary_unary(self, continuation, client_call_details, request):
        metadata = list(client_call_details.metadata or [])
        metadata.append(("x-api-key", self.api_key))
        new_details = _ClientCallDetails(
            method=client_call_details.method,
            timeout=client_call_details.timeout,
            metadata=metadata,
            credentials=client_call_details.credentials,
            wait_for_ready=client_call_details.wait_for_ready,
            compression=client_call_details.compression,
        )
        return continuation(new_details, request)


class RetryInterceptor(grpc.UnaryUnaryClientInterceptor):
    def __init__(self, max_attempts: int, base_backoff_ms: int) -> None:
        self.max_attempts = max_attempts
        self.base_backoff_ms = base_backoff_ms

    def intercept_unary_unary(self, continuation, client_call_details, request):
        last_error = None
        for attempt in range(self.max_attempts):
            response = continuation(client_call_details, request)
            try:
                response.result()
                return response
            except grpc.RpcError as exc:
                last_error = exc
                if exc.code() not in RETRYABLE_CODES or attempt == self.max_attempts - 1:
                    raise
                time.sleep((self.base_backoff_ms * (2 ** attempt)) / 1000)
        raise last_error


class CircuitBreakerInterceptor(grpc.UnaryUnaryClientInterceptor):
    def __init__(self, circuit_breaker: CircuitBreaker) -> None:
        self.circuit_breaker = circuit_breaker

    def intercept_unary_unary(self, continuation, client_call_details, request):
        self.circuit_breaker.before_call()
        try:
            response = continuation(client_call_details, request)
            try:
                response.result()
            except grpc.RpcError as exc:
                if exc.code() in CIRCUIT_BREAKER_CODES:
                    self.circuit_breaker.on_failure()
                else:
                    self.circuit_breaker.on_success()
                raise
            self.circuit_breaker.on_success()
            return response
        except CircuitOpenError as exc:
            raise _ImmediateRpcError(grpc.StatusCode.UNAVAILABLE, str(exc))


class _ClientCallDetails(grpc.ClientCallDetails):
    def __init__(self, method, timeout, metadata, credentials, wait_for_ready, compression):
        self.method = method
        self.timeout = timeout
        self.metadata = metadata
        self.credentials = credentials
        self.wait_for_ready = wait_for_ready
        self.compression = compression


class _ImmediateRpcError(grpc.RpcError):
    def __init__(self, code, details):
        super().__init__()
        self._code = code
        self._details = details

    def code(self):
        return self._code

    def details(self):
        return self._details

import grpc

from flight_service.app.config import settings


class ApiKeyServerInterceptor(grpc.ServerInterceptor):
    def intercept_service(self, continuation, handler_call_details):
        metadata = dict(handler_call_details.invocation_metadata or [])
        api_key = metadata.get("x-api-key")
        if api_key != settings.auth_api_key:
            def abort_fn(request, context):
                context.abort(grpc.StatusCode.UNAUTHENTICATED, "missing or invalid API key")

            return grpc.unary_unary_rpc_method_handler(abort_fn)
        return continuation(handler_call_details)


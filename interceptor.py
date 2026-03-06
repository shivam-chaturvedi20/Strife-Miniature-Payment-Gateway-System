import grpc
from time import time

class AuthorizationInterceptor(grpc.ServerInterceptor):
    def __init__(self, auth_tokens):
        self.auth_tokens = auth_tokens  # Dictionary {token: {"username": str, "timestamp": float}}

    def intercept_service(self, continuation, handler_call_details):
        """Intercept gRPC requests to check authorization tokens."""
        metadata = dict(handler_call_details.invocation_metadata)
        auth_token = metadata.get('authorization', None)

        # Validate token
        if not auth_token or not self.is_authenticated(auth_token):
            context = grpc.ServicerContext()
            context.abort(grpc.StatusCode.UNAUTHENTICATED, "Invalid or expired token")

        # Proceed with request if authenticated
        return continuation(handler_call_details)

    def is_authenticated(self, token):
        """Check if the token exists and has not expired."""
        if token in self.auth_tokens:
            token_data = self.auth_tokens[token]

            # Check if token is expired
            if time() - token_data["timestamp"] > 3600:
                del self.auth_tokens[token]  # ✅ Remove expired token
                return False

            return True  # ✅ Token is valid

        return False  # Token not found

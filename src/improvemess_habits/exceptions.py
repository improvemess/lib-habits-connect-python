"""Errors of the client. Messages never contain tokens."""


class HabitsConnectError(Exception):
    """Base class of every error the client raises."""


class ConnectionFailedError(HabitsConnectError):
    """The service could not be reached, or answered with something that is not the API."""


class ApiError(HabitsConnectError):
    """The service answered with an error."""

    def __init__(
        self, status: int, code: str, message: str, *, request_id: str | None = None
    ) -> None:
        super().__init__(f"{status} {code}: {message}")
        self.status = status
        self.code = code
        self.message = message
        self.request_id = request_id
        """Set with `not_confirmed`: pass it again to retry without recording twice."""


class AuthenticationError(ApiError):
    """401: the access token is not accepted."""


class ForbiddenError(ApiError):
    """403: a scope is missing, or the owner does not allow writing."""


class NotFoundError(ApiError):
    """404: no such habit."""


class ConflictError(ApiError):
    """409: the state on the server does not allow the request."""


class VaultUnreadableError(ConflictError):
    """409 `vault_unreadable`: the user has to sign in again."""


class RateLimitError(ApiError):
    """429: too many requests."""

    retry_after: float | None = None


class ServerError(ApiError):
    """5xx."""

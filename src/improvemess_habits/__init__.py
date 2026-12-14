"""Async client for the habits-connect HTTP API."""

from .client import HabitsConnectClient
from .exceptions import (
    ApiError,
    AuthenticationError,
    ConflictError,
    ConnectionFailedError,
    ForbiddenError,
    HabitsConnectError,
    NotFoundError,
    RateLimitError,
    ServerError,
    VaultUnreadableError,
)
from .models import Entry, Habit, HabitEntries, SubmitResult, Write

__version__ = "0.2.0"

__all__ = [
    "ApiError",
    "AuthenticationError",
    "ConflictError",
    "ConnectionFailedError",
    "Entry",
    "ForbiddenError",
    "Habit",
    "HabitEntries",
    "HabitsConnectClient",
    "HabitsConnectError",
    "NotFoundError",
    "RateLimitError",
    "ServerError",
    "SubmitResult",
    "VaultUnreadableError",
    "Write",
]

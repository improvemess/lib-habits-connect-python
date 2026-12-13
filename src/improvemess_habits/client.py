"""The client. It stores no tokens: subclass it and return a valid one."""

import json
from abc import ABC, abstractmethod
from collections.abc import Mapping
from datetime import date
from typing import Any, Literal
from urllib.parse import quote

import aiohttp

from .exceptions import (
    ApiError,
    AuthenticationError,
    ConflictError,
    ConnectionFailedError,
    ForbiddenError,
    NotFoundError,
    RateLimitError,
    ServerError,
    VaultUnreadableError,
)
from .models import Habit, HabitEntries, SubmitResult, Write

# Listing asks every habits-server, so an answer can take a while.
_TIMEOUT = aiohttp.ClientTimeout(total=60)


def _error(status: int, body: Mapping[str, Any], retry_after: str | None) -> ApiError:
    code = str(body.get("error", "unknown"))
    # The OAuth middleware answers with `error_description` instead of `message`.
    message = str(body.get("message") or body.get("error_description") or "")
    request_id = body.get("requestId")
    cls: type[ApiError] = ApiError
    if status == 401:
        cls = AuthenticationError
    elif status == 403:
        cls = ForbiddenError
    elif status == 404:
        cls = NotFoundError
    elif status == 409:
        cls = VaultUnreadableError if code == "vault_unreadable" else ConflictError
    elif status == 429:
        cls = RateLimitError
    elif status >= 500:
        cls = ServerError
    error = cls(status, code, message, request_id=request_id)
    if isinstance(error, RateLimitError) and retry_after is not None and retry_after.isdigit():
        error.retry_after = float(retry_after)
    return error


class HabitsConnectClient(ABC):
    """Talks to one habits-connect instance.

    Nothing here removes shares or deletes data.
    """

    def __init__(self, session: aiohttp.ClientSession, base_url: str) -> None:
        self._session = session
        self._api = f"{base_url.rstrip('/')}/api/v1"

    @abstractmethod
    async def async_get_access_token(self) -> str:
        """Return a valid access token, refreshed if needed."""

    async def async_get_account_id(self) -> str:
        """A stable id of the account behind the token."""
        data = await self._request("GET", "/me")
        return str(self._field(data, "accountId"))

    async def async_list_habits(self, *, today: date | None = None) -> list[Habit]:
        """Every shared habit. `today` is the user's calendar day, for streak and rate."""
        data = await self._request("GET", "/habits", params=_query(today=today))
        return [Habit.from_dict(h) for h in self._field(data, "habits")]

    async def async_get_entries(
        self,
        share_id: str,
        *,
        start: date | None = None,
        end: date | None = None,
        today: date | None = None,
    ) -> HabitEntries:
        """The days of one habit, both bounds inclusive."""
        params = _query(**{"from": start, "to": end, "today": today})
        data = await self._request(
            "GET", f"/habits/{quote(share_id, safe='')}/entries", params=params
        )
        return HabitEntries.from_dict(data)

    async def async_set_entry(
        self,
        share_id: str,
        day: date,
        *,
        done: bool | None = None,
        amount: float | None = None,
        duration_minutes: float | None = None,
        time_of_day: str | None = None,
        mode: Literal["set", "add"] = "set",
        request_id: str | None = None,
    ) -> SubmitResult:
        """Ask the owner's phone to record a day. Pass `request_id` only to retry."""
        optional = {
            "done": done,
            "amount": amount,
            "durationMinutes": duration_minutes,
            "timeOfDay": time_of_day,
            "requestId": request_id,
        }
        body = {
            "date": day.isoformat(),
            "mode": mode,
            **{key: value for key, value in optional.items() if value is not None},
        }
        path = f"/habits/{quote(share_id, safe='')}/entries"
        return SubmitResult.from_dict(await self._request("POST", path, body=body))

    async def async_get_writes(self, share_id: str) -> list[Write]:
        """What became of the entries sent to a habit, oldest first."""
        data = await self._request("GET", f"/habits/{quote(share_id, safe='')}/writes")
        return [Write.from_dict(w) for w in self._field(data, "writes")]

    @staticmethod
    def _field(data: Mapping[str, Any], key: str) -> Any:
        if key not in data:
            raise ConnectionFailedError(f"Unexpected answer: no {key}")
        return data[key]

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str] | None = None,
        body: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        token = await self.async_get_access_token()
        try:
            async with self._session.request(
                method,
                f"{self._api}{path}",
                params=params,
                json=body,
                headers={"Authorization": f"Bearer {token}"},
                timeout=_TIMEOUT,
                allow_redirects=False,
            ) as response:
                status = response.status
                retry_after = response.headers.get("Retry-After")
                text = await response.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise ConnectionFailedError(f"Request failed: {type(err).__name__}") from err
        data = _object(text)
        if status >= 400:
            raise _error(status, data or {}, retry_after)
        if data is None or status >= 300:
            raise ConnectionFailedError(f"Unexpected answer with status {status}")
        return data


def _object(text: str) -> dict[str, Any] | None:
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _query(**values: date | None) -> dict[str, str]:
    return {key: value.isoformat() for key, value in values.items() if value is not None}

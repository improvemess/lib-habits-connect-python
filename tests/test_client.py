import json
from collections.abc import AsyncIterator
from datetime import date
from pathlib import Path
from typing import Any

import aiohttp
import jsonschema
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

import improvemess_habits as lib

SPEC = json.loads((Path(__file__).parent / "openapi.json").read_text())

HABIT = {
    "shareId": "s1",
    "label": "Run",
    "sharedBy": "Anna",
    "status": "active",
    "writable": True,
    "name": "Running",
    "kind": "YES_NO",
    "currentStatus": "YES",
    "lastCheckInDate": "2026-12-13",
    "currentStreakDays": 3,
    "completionRateLast30Days": 0.5,
}
LIST = {"habits": [HABIT]}
JOINT = {**HABIT, "joint": True, "jointlyDoneToday": False, "missingMembers": 1}
JOINT_ENTRIES = {
    "habit": {**JOINT, "revision": 4},
    "entries": [{"date": "2026-12-13", "state": "UNKNOWN"}],
}
ENTRIES = {
    "habit": {**HABIT, "revision": 4},
    "entries": [{"date": "2026-12-13", "state": "YES"}],
    "pendingDates": ["2026-12-14"],
}
SUBMIT = {"requestId": "r1", "status": "pending"}
WRITES = {
    "writes": [
        {"requestId": "r1", "status": "applied", "waiting": False, "unverifiedAnswer": False}
    ]
}


@pytest.mark.parametrize(
    ("path", "method", "status", "example"),
    [
        ("/habits", "get", "200", LIST),
        ("/habits", "get", "200", {"habits": [JOINT]}),
        ("/habits/{shareId}/entries", "get", "200", JOINT_ENTRIES),
        ("/habits/{shareId}/entries", "get", "200", ENTRIES),
        ("/habits/{shareId}/entries", "post", "202", SUBMIT),
        ("/habits/{shareId}/writes", "get", "200", WRITES),
    ],
)
def test_examples_match_openapi(path: str, method: str, status: str, example: object) -> None:
    content = SPEC["paths"][path][method]["responses"][status]["content"]
    jsonschema.validate(example, content["application/json"]["schema"])


class Client(lib.HabitsConnectClient):
    async def async_get_access_token(self) -> str:
        return "token"


class Api:
    """Answers every request with what the test set, and remembers the request."""

    def __init__(self) -> None:
        self.status = 200
        self.body: Any = {}
        self.headers: dict[str, str] = {}
        self.seen: list[tuple[str, str, Any]] = []

    async def handle(self, request: web.Request) -> web.Response:
        assert request.headers["Authorization"] == "Bearer token"
        sent = await request.json() if request.can_read_body else None
        self.seen.append((request.method, request.path_qs, sent))
        text = self.body if isinstance(self.body, str) else json.dumps(self.body)
        return web.Response(status=self.status, text=text, headers=self.headers)


@pytest.fixture
async def setup() -> AsyncIterator[tuple[Client, Api]]:
    api = Api()
    app = web.Application()
    app.router.add_route("*", "/{path:.*}", api.handle)
    async with TestServer(app) as server, aiohttp.ClientSession() as session:
        yield Client(session, str(server.make_url("/"))), api


async def test_reads(setup: tuple[Client, Api]) -> None:
    client, api = setup
    api.body = {"accountId": "abc"}
    assert await client.async_get_account_id() == "abc"

    api.body = LIST
    [habit] = await client.async_list_habits(today=date(2026, 12, 13))
    assert habit.last_check_in_date == date(2026, 12, 13)
    assert habit.writable

    api.body = ENTRIES
    result = await client.async_get_entries("s/1", start=date(2026, 12, 1))
    assert result.entries[0].state == "YES"
    assert result.pending_dates == (date(2026, 12, 14),)

    api.body = WRITES
    assert (await client.async_get_writes("s1"))[0].status == "applied"

    assert [path for _, path, _ in api.seen] == [
        "/api/v1/me",
        "/api/v1/habits?today=2026-12-13",
        "/api/v1/habits/s%2F1/entries?from=2026-12-01",
        "/api/v1/habits/s1/writes",
    ]


async def test_joint_fields(setup: tuple[Client, Api]) -> None:
    client, api = setup
    api.body = {"habits": [JOINT, {**HABIT, "joint": True}, {**HABIT, "joint": False}, HABIT]}
    habits = await client.async_list_habits()
    assert [(h.joint, h.jointly_done_today, h.missing_members) for h in habits] == [
        (True, False, 1),
        (True, None, None),
        (False, None, None),
        (None, None, None),
    ]

    api.body = JOINT_ENTRIES
    result = await client.async_get_entries("s1")
    assert (result.habit.joint, result.habit.missing_members) == (True, 1)
    assert (result.entries[0].state, result.entries[0].value) == ("UNKNOWN", None)


async def test_set_entry_sends_only_given_fields(setup: tuple[Client, Api]) -> None:
    client, api = setup
    api.status, api.body = 202, SUBMIT
    result = await client.async_set_entry("s1", date(2026, 12, 13), done=False)
    assert result.status == "pending"
    assert api.seen[0][2] == {"date": "2026-12-13", "mode": "set", "done": False}


@pytest.mark.parametrize(
    ("status", "code", "error"),
    [
        (401, "invalid_token", lib.AuthenticationError),
        (403, "insufficient_scope", lib.ForbiddenError),
        (404, "unknown_habit", lib.NotFoundError),
        (409, "vault_unreadable", lib.VaultUnreadableError),
        (409, "kind_unsupported", lib.ConflictError),
        (429, "rate_limited", lib.RateLimitError),
        (502, "not_confirmed", lib.ServerError),
        (400, "bad_request", lib.ApiError),
    ],
)
async def test_errors(
    setup: tuple[Client, Api], status: int, code: str, error: type[lib.ApiError]
) -> None:
    client, api = setup
    api.status = status
    api.body = {"error": code, "message": "why", "requestId": "r9"}
    api.headers = {"Retry-After": "30"}
    with pytest.raises(error) as caught:
        await client.async_list_habits()
    assert type(caught.value) is error
    assert (caught.value.code, caught.value.request_id) == (code, "r9")
    if isinstance(caught.value, lib.RateLimitError):
        assert caught.value.retry_after == 30


@pytest.mark.parametrize(("status", "body"), [(200, "<html>"), (302, "{}"), (200, "{}")])
async def test_answers_that_are_not_the_api(
    setup: tuple[Client, Api], status: int, body: str
) -> None:
    client, api = setup
    api.status, api.body = status, body
    with pytest.raises(lib.ConnectionFailedError):
        await client.async_list_habits()


async def test_unreachable() -> None:
    async with aiohttp.ClientSession() as session:
        with pytest.raises(lib.ConnectionFailedError):
            await Client(session, "http://127.0.0.1:1").async_list_habits()

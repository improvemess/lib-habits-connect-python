"""What the API answers. Unknown fields are ignored, so that the server can add some.

States and kinds are plain strings for the same reason.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any


def _date(value: str | None) -> date | None:
    return None if value is None else date.fromisoformat(value)


@dataclass(frozen=True, slots=True)
class Habit:
    """One habit a friend shares with the user."""

    share_id: str
    label: str
    shared_by: str | None = None
    server_host: str | None = None
    status: str | None = None
    """active, inactive, ended, error, revoked or stale-key."""
    writable: bool = False
    name: str | None = None
    kind: str | None = None
    """YES_NO, MEASURABLE, DURATION, TIME_OF_DAY or RECORD_ONLY."""
    unit: str | None = None
    current_status: str | None = None
    """State of the latest day with an entry: YES, NO, SKIP, VALUE, UNKNOWN or NONE."""
    last_check_in_date: date | None = None
    current_streak_days: int | None = None
    completion_rate_last_30_days: float | None = None
    """Between 0 and 1."""
    joint: bool | None = None
    """Done only when every member did it. None: unknown (unreadable or manage-only token)."""
    jointly_done_today: bool | None = None
    """For the day, week, month or year containing `today`. None: no result, not "missed"."""
    missing_members: int | None = None
    """Members who have not (yet) done it. None: no result."""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Habit":
        return cls(
            share_id=data["shareId"],
            label=data["label"],
            shared_by=data.get("sharedBy"),
            server_host=data.get("serverHost"),
            status=data.get("status"),
            writable=data.get("writable", False),
            name=data.get("name"),
            kind=data.get("kind"),
            unit=data.get("unit"),
            current_status=data.get("currentStatus"),
            last_check_in_date=_date(data.get("lastCheckInDate")),
            current_streak_days=data.get("currentStreakDays"),
            completion_rate_last_30_days=data.get("completionRateLast30Days"),
            joint=data.get("joint"),
            jointly_done_today=data.get("jointlyDoneToday"),
            missing_members=data.get("missingMembers"),
        )


@dataclass(frozen=True, slots=True)
class Entry:
    """One day of a habit.

    In a joint habit, a day without an entry of the sharer has the state UNKNOWN and no value.
    """

    date: date
    state: str
    value: float | None = None


@dataclass(frozen=True, slots=True)
class HabitEntries:
    """A habit with its days."""

    habit: Habit
    entries: tuple[Entry, ...]
    pending_dates: tuple[date, ...] = ()

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "HabitEntries":
        return cls(
            habit=Habit.from_dict(data["habit"]),
            entries=tuple(
                Entry(date.fromisoformat(e["date"]), e["state"], e.get("value"))
                for e in data["entries"]
            ),
            pending_dates=tuple(date.fromisoformat(d) for d in data.get("pendingDates", ())),
        )


@dataclass(frozen=True, slots=True)
class SubmitResult:
    """The answer to a sent entry. `pending` means: not recorded yet."""

    request_id: str
    status: str
    reason: str | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SubmitResult":
        return cls(data["requestId"], data["status"], data.get("reason"))


@dataclass(frozen=True, slots=True)
class Write:
    """What became of a sent entry."""

    request_id: str
    status: str
    waiting: bool
    reason: str | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Write":
        return cls(data["requestId"], data["status"], data["waiting"], data.get("reason"))

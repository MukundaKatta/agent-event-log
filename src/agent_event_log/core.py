"""Timestamped append-only event log for LLM agent runs.

Record structured events as an agent loop progresses — tool calls,
LLM responses, errors, state transitions — and query them by kind,
level, or time range.

Example::

    from agent_event_log import AgentEventLog

    log = AgentEventLog()

    log.info("agent.start", "Agent loop started")
    log.info("tool.call", "Calling search tool", data={"query": "python retry"})
    log.warning("rate.limit", "Hit rate limit, backing off")
    log.error("tool.error", "Search tool returned 500")

    print(log.count())                        # 4
    print(log.by_kind("tool.call")[0].message)  # "Calling search tool"
    print(log.errors())                       # [EventEntry(...)]
    print(log.to_list())                      # list of dicts
"""

from __future__ import annotations

import time
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any


@dataclass
class EventEntry:
    """A single event record.

    Attributes:
        kind:      Dot-separated event kind (e.g. ``"tool.call"``).
        message:   Human-readable description.
        level:     Severity level: ``"debug"``, ``"info"``, ``"warning"``,
                   or ``"error"``.
        timestamp: Unix timestamp (seconds) when the event was created.
        data:      Optional structured payload.
        index:     0-based position in the log.
    """

    kind: str
    message: str
    level: str = "info"
    timestamp: float = field(default_factory=time.time)
    data: dict[str, Any] = field(default_factory=dict)
    index: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Return a plain dict representation."""
        return {
            "index": self.index,
            "kind": self.kind,
            "level": self.level,
            "message": self.message,
            "timestamp": self.timestamp,
            "data": deepcopy(self.data),
        }


_LEVELS = {"debug", "info", "warning", "error"}


class AgentEventLog:
    """Append-only log of :class:`EventEntry` objects.

    Args:
        clock: Callable that returns the current time as a float
               (defaults to :func:`time.time`). Inject a fake clock
               in tests for deterministic timestamps.
    """

    def __init__(
        self,
        clock: Any = None,
    ) -> None:
        self._entries: list[EventEntry] = []
        self._clock = clock or time.time

    # ------------------------------------------------------------------
    # Append helpers
    # ------------------------------------------------------------------

    def append(
        self,
        kind: str,
        message: str,
        *,
        level: str = "info",
        data: dict[str, Any] | None = None,
    ) -> AgentEventLog:
        """Append a new event.

        Args:
            kind:    Dot-separated event kind.
            message: Human-readable description.
            level:   Severity (``"debug"``, ``"info"``, ``"warning"``,
                     ``"error"``).
            data:    Optional payload dict.

        Returns:
            ``self`` for chaining.

        Raises:
            ValueError: If *level* is not one of the recognised values.
        """
        if level not in _LEVELS:
            raise ValueError(
                f"Unknown level {level!r}; choose from {sorted(_LEVELS)}"
            )
        entry = EventEntry(
            kind=kind,
            message=message,
            level=level,
            timestamp=self._clock(),
            data=deepcopy(data) if data else {},
            index=len(self._entries),
        )
        self._entries.append(entry)
        return self

    def debug(
        self,
        kind: str,
        message: str,
        *,
        data: dict[str, Any] | None = None,
    ) -> AgentEventLog:
        """Append a DEBUG-level event."""
        return self.append(kind, message, level="debug", data=data)

    def info(
        self,
        kind: str,
        message: str,
        *,
        data: dict[str, Any] | None = None,
    ) -> AgentEventLog:
        """Append an INFO-level event."""
        return self.append(kind, message, level="info", data=data)

    def warning(
        self,
        kind: str,
        message: str,
        *,
        data: dict[str, Any] | None = None,
    ) -> AgentEventLog:
        """Append a WARNING-level event."""
        return self.append(kind, message, level="warning", data=data)

    def error(
        self,
        kind: str,
        message: str,
        *,
        data: dict[str, Any] | None = None,
    ) -> AgentEventLog:
        """Append an ERROR-level event."""
        return self.append(kind, message, level="error", data=data)

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def count(self) -> int:
        """Total number of logged events."""
        return len(self._entries)

    def count_by_level(self, level: str) -> int:
        """Number of events at *level*."""
        return sum(1 for e in self._entries if e.level == level)

    def count_by_kind(self, kind: str) -> int:
        """Number of events with *kind*."""
        return sum(1 for e in self._entries if e.kind == kind)

    def by_level(self, level: str) -> list[EventEntry]:
        """Return copies of all events at *level*."""
        return [deepcopy(e) for e in self._entries if e.level == level]

    def by_kind(self, kind: str) -> list[EventEntry]:
        """Return copies of all events with *kind*."""
        return [deepcopy(e) for e in self._entries if e.kind == kind]

    def by_kind_prefix(self, prefix: str) -> list[EventEntry]:
        """Return copies of all events whose kind starts with *prefix*."""
        return [
            deepcopy(e)
            for e in self._entries
            if e.kind.startswith(prefix)
        ]

    def errors(self) -> list[EventEntry]:
        """Return copies of all ERROR-level events."""
        return self.by_level("error")

    def warnings(self) -> list[EventEntry]:
        """Return copies of all WARNING-level events."""
        return self.by_level("warning")

    def last(self, n: int = 1) -> list[EventEntry]:
        """Return deep copies of the *n* most recent events (oldest first).

        ``n=0`` returns an empty list. Negative *n* is treated as ``0``.
        """
        if n <= 0:
            return []
        return [deepcopy(e) for e in self._entries[-n:]]

    def first(self, n: int = 1) -> list[EventEntry]:
        """Return deep copies of the *n* oldest events.

        ``n=0`` returns an empty list. Negative *n* is treated as ``0``.
        """
        if n <= 0:
            return []
        return [deepcopy(e) for e in self._entries[:n]]

    def since(self, timestamp: float) -> list[EventEntry]:
        """Return copies of events with timestamp >= *timestamp*."""
        return [
            deepcopy(e)
            for e in self._entries
            if e.timestamp >= timestamp
        ]

    def kinds(self) -> list[str]:
        """Return sorted list of distinct event kinds seen."""
        return sorted({e.kind for e in self._entries})

    def has_error(self) -> bool:
        """Return ``True`` if any ERROR-level event has been logged."""
        return any(e.level == "error" for e in self._entries)

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------

    def entries(self) -> list[EventEntry]:
        """Return deep copies of all entries (oldest first)."""
        return [deepcopy(e) for e in self._entries]

    def to_list(self) -> list[dict[str, Any]]:
        """Return all entries as plain dicts."""
        return [e.to_dict() for e in self._entries]

    # ------------------------------------------------------------------
    # Reset
    # ------------------------------------------------------------------

    def clear(self) -> AgentEventLog:
        """Remove all entries.

        Returns ``self`` for chaining.
        """
        self._entries.clear()
        return self

    # ------------------------------------------------------------------
    # Dunder
    # ------------------------------------------------------------------

    def __len__(self) -> int:
        return len(self._entries)

    def __repr__(self) -> str:
        return (
            f"AgentEventLog(count={self.count()}, "
            f"errors={self.count_by_level('error')})"
        )

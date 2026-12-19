"""Execution tracing shared by every algorithm in this package.

Algorithms receive a tracer and report two kinds of information:

* counters (comparisons, swaps, probes, ...) through ``tracer.count``
* step events through ``tracer.emit``, each with a snapshot of the state

The application passes ``NULL_TRACER`` so tracing costs almost nothing.
Benchmarks pass a ``Tracer(record_events=False)`` to collect counters only.
The Simulation Lab passes a full ``Tracer`` and replays the events.

Snapshots are taken with a callable (``state=lambda: {...}``) so the work of
building them is skipped entirely when events are not recorded.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from typing import Any

StateFactory = Callable[[], dict[str, Any]]


class TraceLimitReached(Exception):
    """Raised internally when a tracer reaches its event limit."""


class Tracer:
    """Collects counters and, optionally, step events."""

    def __init__(self, record_events: bool = True, limit: int = 4000) -> None:
        self.record_events = record_events
        self.limit = limit
        self.counters: Counter[str] = Counter()
        self.events: list[dict[str, Any]] = []
        self.truncated = False

    @property
    def enabled(self) -> bool:
        """True when step events are being recorded."""
        return self.record_events and not self.truncated

    def count(self, name: str, amount: int = 1) -> None:
        self.counters[name] += amount

    def emit(
        self,
        kind: str,
        message: str,
        line: int | None = None,
        state: StateFactory | None = None,
    ) -> None:
        if not self.enabled:
            return
        if len(self.events) >= self.limit:
            self.truncated = True
            return
        self.events.append(
            {
                "step": len(self.events),
                "kind": kind,
                "message": message,
                "line": line,
                "counters": dict(self.counters),
                "state": state() if state is not None else {},
            }
        )


class NullTracer(Tracer):
    """Tracer that records nothing. Used on the application hot path."""

    def __init__(self) -> None:
        super().__init__(record_events=False, limit=0)

    @property
    def enabled(self) -> bool:
        return False

    def count(self, name: str, amount: int = 1) -> None:  # noqa: ARG002
        return None

    def emit(self, *args: Any, **kwargs: Any) -> None:  # noqa: ARG002
        return None


NULL_TRACER = NullTracer()


class CountingView(Tracer):
    """Forwards counters to a parent tracer but records no events.

    Used when an algorithm calls a helper that has its own events (for
    example Dijkstra's heap or the merge sort inside the suffix array), so
    the helper's operations are counted without mixing in its snapshots.
    """

    def __init__(self, parent: Tracer) -> None:
        super().__init__(record_events=False, limit=0)
        self.parent = parent

    @property
    def enabled(self) -> bool:
        return False

    def count(self, name: str, amount: int = 1) -> None:
        self.parent.count(name, amount)

    def emit(self, *args, **kwargs) -> None:  # noqa: ARG002
        return None

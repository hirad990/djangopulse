from __future__ import annotations

import math
import threading
from collections import defaultdict, deque
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True, slots=True)
class PulseEvent:
    timestamp: str
    request_id: str
    method: str
    route: str
    status_code: int
    duration_ms: float
    query_count: int
    query_time_ms: float
    slow: bool
    exception: bool

    @classmethod
    def create(
        cls,
        *,
        request_id: str,
        method: str,
        route: str,
        status_code: int,
        duration_ms: float,
        query_count: int,
        query_time_ms: float,
        slow: bool,
        exception: bool,
    ) -> "PulseEvent":
        return cls(
            timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            request_id=request_id,
            method=method,
            route=route,
            status_code=status_code,
            duration_ms=round(duration_ms, 3),
            query_count=query_count,
            query_time_ms=round(query_time_ms, 3),
            slow=slow,
            exception=exception,
        )


class PulseStore:
    """Thread-safe, bounded storage for recent request events."""

    def __init__(self, max_events: int = 2000) -> None:
        self._lock = threading.RLock()
        self._max_events = max(1, int(max_events))
        self._events: deque[PulseEvent] = deque(maxlen=self._max_events)

    def configure(self, max_events: int) -> None:
        capacity = max(1, int(max_events))
        with self._lock:
            if capacity == self._max_events:
                return
            self._events = deque(self._events, maxlen=capacity)
            self._max_events = capacity

    def record(self, event: PulseEvent) -> None:
        with self._lock:
            self._events.append(event)

    def reset(self) -> None:
        with self._lock:
            self._events.clear()

    def events(self) -> list[PulseEvent]:
        with self._lock:
            return list(self._events)

    @staticmethod
    def _percentile(values: list[float], percentile: float) -> float:
        if not values:
            return 0.0
        ordered = sorted(values)
        index = max(0, math.ceil(percentile * len(ordered)) - 1)
        return round(ordered[index], 3)

    def snapshot(self, recent_limit: int = 20) -> dict[str, Any]:
        events = self.events()
        durations = [event.duration_ms for event in events]
        endpoint_data: dict[str, list[PulseEvent]] = defaultdict(list)
        for event in events:
            endpoint_data[event.route].append(event)

        endpoints = []
        for route, route_events in endpoint_data.items():
            route_durations = [event.duration_ms for event in route_events]
            endpoints.append(
                {
                    "route": route,
                    "requests": len(route_events),
                    "avg_duration_ms": round(sum(route_durations) / len(route_events), 3),
                    "p95_duration_ms": self._percentile(route_durations, 0.95),
                    "errors": sum(event.status_code >= 500 or event.exception for event in route_events),
                    "queries": sum(event.query_count for event in route_events),
                }
            )
        endpoints.sort(key=lambda item: item["avg_duration_ms"], reverse=True)

        limit = max(0, int(recent_limit))
        recent_events = events[-limit:] if limit else []

        return {
            "summary": {
                "requests": len(events),
                "avg_duration_ms": round(sum(durations) / len(durations), 3) if durations else 0.0,
                "p50_duration_ms": self._percentile(durations, 0.50),
                "p95_duration_ms": self._percentile(durations, 0.95),
                "errors": sum(event.status_code >= 500 or event.exception for event in events),
                "slow_requests": sum(event.slow for event in events),
                "queries": sum(event.query_count for event in events),
                "query_time_ms": round(sum(event.query_time_ms for event in events), 3),
                "window_size": self._max_events,
            },
            "endpoints": endpoints[:20],
            "recent": [asdict(event) for event in reversed(recent_events)],
        }


store = PulseStore()

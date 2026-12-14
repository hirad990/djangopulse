from __future__ import annotations

import math
import threading
from collections import Counter, defaultdict, deque
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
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
    exception_type: str = ""
    view_name: str = ""
    is_ajax: bool = False
    is_secure: bool = False
    response_bytes: int = 0
    content_type: str = ""
    duplicate_queries: int = 0
    db_alias_counts: tuple[tuple[str, int], ...] = ()
    query_fingerprints: tuple[str, ...] = ()

    @classmethod
    def create(
        cls, *, request_id: str, method: str, route: str, status_code: int,
        duration_ms: float, query_count: int, query_time_ms: float, slow: bool,
        exception: bool, exception_type: str = "", view_name: str = "",
        is_ajax: bool = False, is_secure: bool = False, response_bytes: int = 0,
        content_type: str = "", duplicate_queries: int = 0,
        db_alias_counts: dict[str, int] | None = None,
        query_fingerprints: tuple[str, ...] = (),
    ) -> "PulseEvent":
        aliases = tuple(sorted((str(key), int(value)) for key, value in (db_alias_counts or {}).items()))
        return cls(
            timestamp=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            request_id=request_id, method=method, route=route, status_code=int(status_code),
            duration_ms=round(max(0.0, duration_ms), 3), query_count=max(0, int(query_count)),
            query_time_ms=round(max(0.0, query_time_ms), 3), slow=bool(slow),
            exception=bool(exception), exception_type=str(exception_type)[:120],
            view_name=str(view_name)[:160], is_ajax=bool(is_ajax), is_secure=bool(is_secure),
            response_bytes=max(0, int(response_bytes)),
            content_type=str(content_type).split(";", 1)[0][:120],
            duplicate_queries=max(0, int(duplicate_queries)),
            db_alias_counts=aliases, query_fingerprints=tuple(query_fingerprints[:20]),
        )


@dataclass(frozen=True, slots=True)
class PulseSpan:
    timestamp: str
    name: str
    duration_ms: float
    failed: bool


class PulseStore:
    """Thread-safe, bounded storage for request events and custom timing spans."""

    def __init__(self, max_events: int = 2000, max_spans: int = 500) -> None:
        self._lock = threading.RLock()
        self._max_events = max(1, int(max_events))
        self._events: deque[PulseEvent] = deque(maxlen=self._max_events)
        self._spans: deque[PulseSpan] = deque(maxlen=max(1, int(max_spans)))

    def configure(self, max_events: int) -> None:
        capacity = max(1, int(max_events))
        with self._lock:
            if capacity != self._max_events:
                self._events = deque(self._events, maxlen=capacity)
                self._max_events = capacity

    def record(self, event: PulseEvent) -> None:
        with self._lock:
            self._events.append(event)

    def record_span(self, name: str, duration_ms: float, failed: bool = False) -> None:
        span = PulseSpan(
            timestamp=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            name=str(name).strip()[:120] or "unnamed",
            duration_ms=round(max(0.0, float(duration_ms)), 3),
            failed=bool(failed),
        )
        with self._lock:
            self._spans.append(span)

    def reset(self) -> None:
        with self._lock:
            self._events.clear()
            self._spans.clear()

    def events(self) -> list[PulseEvent]:
        with self._lock:
            return list(self._events)

    def spans(self) -> list[PulseSpan]:
        with self._lock:
            return list(self._spans)

    @staticmethod
    def _percentile(values: list[float], percentile: float) -> float:
        if not values:
            return 0.0
        ordered = sorted(values)
        index = max(0, min(len(ordered) - 1, math.ceil(percentile * len(ordered)) - 1))
        return round(ordered[index], 3)

    @staticmethod
    def _parse_time(value: str) -> datetime | None:
        try:
            parsed = datetime.fromisoformat(value)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except (TypeError, ValueError):
            return None

    def snapshot(self, recent_limit: int = 20, apdex_t_ms: float = 500.0) -> dict[str, Any]:
        events, spans = self.events(), self.spans()
        now = datetime.now(timezone.utc)
        durations = [event.duration_ms for event in events]
        query_times = [event.query_time_ms for event in events]
        total, total_queries = len(events), sum(event.query_count for event in events)
        errors = sum(event.status_code >= 500 or event.exception for event in events)
        slow = sum(event.slow for event in events)
        total_query_time = round(sum(query_times), 3)
        response_bytes = sum(event.response_bytes for event in events)
        parsed_times = [(event, self._parse_time(event.timestamp)) for event in events]

        endpoint_data: dict[str, list[PulseEvent]] = defaultdict(list)
        view_counts: Counter[str] = Counter()
        for event in events:
            endpoint_data[event.route].append(event)
            if event.view_name:
                view_counts[event.view_name] += 1

        endpoints = []
        for route, group in endpoint_data.items():
            values = [event.duration_ms for event in group]
            route_errors = sum(event.status_code >= 500 or event.exception for event in group)
            route_queries = sum(event.query_count for event in group)
            endpoints.append({
                "route": route, "requests": len(group),
                "avg_duration_ms": round(sum(values) / len(group), 3),
                "min_duration_ms": round(min(values), 3), "max_duration_ms": round(max(values), 3),
                "p50_duration_ms": self._percentile(values, .50),
                "p95_duration_ms": self._percentile(values, .95),
                "errors": route_errors, "error_rate": round(route_errors / len(group) * 100, 2),
                "slow_requests": sum(event.slow for event in group),
                "queries": route_queries, "avg_queries": round(route_queries / len(group), 2),
                "query_time_ms": round(sum(event.query_time_ms for event in group), 3),
            })
        endpoints.sort(key=lambda item: item["avg_duration_ms"], reverse=True)
        by_requests = sorted(endpoints, key=lambda item: item["requests"], reverse=True)
        by_errors = sorted(endpoints, key=lambda item: (item["errors"], item["error_rate"]), reverse=True)

        def since(seconds: int) -> int:
            cutoff = now - timedelta(seconds=seconds)
            return sum(1 for _, stamp in parsed_times if stamp is not None and stamp >= cutoff)

        method_counts = Counter(event.method for event in events)
        status_counts = Counter(str(event.status_code) for event in events)
        family_counts = Counter(f"{event.status_code // 100}xx" for event in events)
        content_types = Counter(event.content_type or "unknown" for event in events)
        alias_counts: Counter[str] = Counter()
        fingerprint_counts: Counter[str] = Counter()
        exception_counts: Counter[str] = Counter()
        for event in events:
            alias_counts.update(dict(event.db_alias_counts))
            fingerprint_counts.update(event.query_fingerprints)
            if event.exception_type:
                exception_counts[event.exception_type] += 1

        time_series = []
        for index in range(12):
            end = now - timedelta(seconds=(11 - index) * 300)
            start = end - timedelta(seconds=300)
            group = [event for event, stamp in parsed_times if stamp is not None and start < stamp <= end]
            values = [event.duration_ms for event in group]
            time_series.append({
                "label": start.strftime("%H:%M"), "requests": len(group),
                "avg_duration_ms": round(sum(values) / len(group), 3) if group else 0.0,
                "errors": sum(event.status_code >= 500 or event.exception for event in group),
            })

        threshold = max(1.0, float(apdex_t_ms))
        satisfied = sum(event.duration_ms <= threshold for event in events)
        tolerating = sum(threshold < event.duration_ms <= threshold * 4 for event in events)
        apdex = round((satisfied + tolerating / 2) / total, 3) if total else 1.0

        custom: dict[str, list[PulseSpan]] = defaultdict(list)
        for span in spans:
            custom[span.name].append(span)
        custom_metrics = []
        for name, group in custom.items():
            values = [span.duration_ms for span in group]
            custom_metrics.append({
                "name": name, "count": len(group),
                "avg_duration_ms": round(sum(values) / len(values), 3),
                "max_duration_ms": round(max(values), 3),
                "failures": sum(span.failed for span in group),
            })
        custom_metrics.sort(key=lambda item: item["avg_duration_ms"], reverse=True)

        limit = max(0, int(recent_limit))
        recent = events[-limit:] if limit else []
        slowest = sorted(events, key=lambda event: event.duration_ms, reverse=True)[:10]
        summary = {
            "requests": total,
            "avg_duration_ms": round(sum(durations) / total, 3) if total else 0.0,
            "min_duration_ms": round(min(durations), 3) if durations else 0.0,
            "max_duration_ms": round(max(durations), 3) if durations else 0.0,
            "median_duration_ms": self._percentile(durations, .50),
            "p50_duration_ms": self._percentile(durations, .50),
            "p75_duration_ms": self._percentile(durations, .75),
            "p90_duration_ms": self._percentile(durations, .90),
            "p95_duration_ms": self._percentile(durations, .95),
            "p99_duration_ms": self._percentile(durations, .99),
            "errors": errors, "error_rate": round(errors / total * 100, 2) if total else 0.0,
            "exception_counts": dict(exception_counts),
            "slow_requests": slow, "slow_rate": round(slow / total * 100, 2) if total else 0.0,
            "queries": total_queries, "query_time_ms": total_query_time,
            "avg_queries_per_request": round(total_queries / total, 2) if total else 0.0,
            "avg_query_time_ms": round(total_query_time / total_queries, 3) if total_queries else 0.0,
            "duplicate_queries": sum(event.duplicate_queries for event in events),
            "response_bytes": response_bytes,
            "avg_response_bytes": round(response_bytes / total) if total else 0,
            "ajax_requests": sum(event.is_ajax for event in events),
            "secure_requests": sum(event.is_secure for event in events),
            "route_count": len(endpoint_data),
            "requests_last_60s": since(60), "requests_last_5m": since(300),
            "requests_last_15m": since(900), "requests_last_1h": since(3600),
            "apdex": apdex, "apdex_threshold_ms": threshold, "window_size": self._max_events,
        }
        return {
            "summary": summary,
            "requests_by_method": dict(method_counts),
            "requests_by_status": dict(status_counts),
            "requests_by_status_family": dict(family_counts),
            "responses_by_content_type": dict(content_types),
            "views_by_name": dict(view_counts),
            "database": {
                "queries": total_queries, "time_ms": total_query_time,
                "by_alias": dict(alias_counts),
                "top_fingerprints": [
                    {"fingerprint": key, "count": count}
                    for key, count in fingerprint_counts.most_common(10)
                ],
            },
            "time_series": time_series,
            "endpoints": endpoints[:20],
            "endpoint_rankings": {"by_requests": by_requests[:10], "by_errors": by_errors[:10]},
            "recent": [asdict(event) for event in reversed(recent)],
            "slowest_requests": [
                {"request_id": event.request_id, "method": event.method, "route": event.route,
                 "status_code": event.status_code, "duration_ms": event.duration_ms,
                 "query_count": event.query_count, "timestamp": event.timestamp}
                for event in slowest
            ],
            "custom_metrics": custom_metrics,
        }


store = PulseStore()

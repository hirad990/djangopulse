from __future__ import annotations

import random
import secrets
import threading
from contextlib import ExitStack
from time import perf_counter
from typing import Any, Callable

from asgiref.sync import iscoroutinefunction, markcoroutinefunction
from django.db import connections

from .conf import get_config
from .store import PulseEvent, store


class _RequestTrace:
    def __init__(self) -> None:
        self.started_at = perf_counter()
        self.query_count = 0
        self.query_time_ms = 0.0
        self._lock = threading.Lock()

    def execute_wrapper(
        self,
        execute: Callable[..., Any],
        sql: str,
        params: Any,
        many: bool,
        context: dict[str, Any],
    ) -> Any:
        started = perf_counter()
        try:
            return execute(sql, params, many, context)
        finally:
            elapsed = (perf_counter() - started) * 1000
            with self._lock:
                self.query_count += 1
                self.query_time_ms += elapsed

    def query_metrics(self) -> tuple[int, float]:
        with self._lock:
            return self.query_count, self.query_time_ms


class PulseMiddleware:
    """Collect lightweight request metrics without storing request contents."""

    sync_capable = True
    async_capable = True

    def __init__(self, get_response: Callable[..., Any]) -> None:
        self.get_response = get_response
        self.is_async = iscoroutinefunction(get_response)
        self.config = get_config()
        store.configure(self.config.max_events)
        if self.is_async:
            markcoroutinefunction(self)

    def __call__(self, request: Any) -> Any:
        if self.is_async:
            return self.__acall__(request)
        return self.__scall__(request)

    def _should_track(self, request: Any) -> bool:
        if not self.config.enabled or self.config.sample_rate <= 0:
            return False
        path = getattr(request, "path_info", "") or "/"
        if any(path.startswith(prefix) for prefix in self.config.excluded_path_prefixes):
            return False
        return self.config.sample_rate >= 1 or random.random() < self.config.sample_rate

    def _query_stack(self, trace: _RequestTrace) -> ExitStack:
        stack = ExitStack()
        if self.config.track_queries:
            try:
                for connection in connections.all():
                    stack.enter_context(connection.execute_wrapper(trace.execute_wrapper))
            except Exception:
                stack.close()
                raise
        return stack

    def _finish(
        self,
        request: Any,
        trace: _RequestTrace,
        request_id: str,
        status_code: int,
        had_exception: bool,
    ) -> None:
        duration_ms = (perf_counter() - trace.started_at) * 1000
        query_count, query_time_ms = trace.query_metrics()
        match = getattr(request, "resolver_match", None)
        route = getattr(match, "route", None) or getattr(match, "view_name", None)
        if not route:
            route = getattr(request, "path_info", "/") or "/"
        store.record(
            PulseEvent.create(
                request_id=request_id,
                method=getattr(request, "method", "UNKNOWN"),
                route=str(route),
                status_code=status_code,
                duration_ms=duration_ms,
                query_count=query_count,
                query_time_ms=query_time_ms,
                slow=duration_ms >= self.config.slow_request_ms,
                exception=had_exception,
            )
        )

    def __scall__(self, request: Any) -> Any:
        if not self._should_track(request):
            return self.get_response(request)

        trace = _RequestTrace()
        request_id = secrets.token_hex(8)
        request._djangopulse_id = request_id
        status_code = 500
        had_exception = False
        try:
            with self._query_stack(trace):
                response = self.get_response(request)
            status_code = int(getattr(response, "status_code", 200))
            if self.config.add_response_header and hasattr(response, "__setitem__"):
                response["X-DjangoPulse-ID"] = request_id
            return response
        except BaseException:
            had_exception = True
            raise
        finally:
            self._finish(request, trace, request_id, status_code, had_exception)

    async def __acall__(self, request: Any) -> Any:
        if not self._should_track(request):
            return await self.get_response(request)

        trace = _RequestTrace()
        request_id = secrets.token_hex(8)
        request._djangopulse_id = request_id
        status_code = 500
        had_exception = False
        try:
            with self._query_stack(trace):
                response = await self.get_response(request)
            status_code = int(getattr(response, "status_code", 200))
            if self.config.add_response_header and hasattr(response, "__setitem__"):
                response["X-DjangoPulse-ID"] = request_id
            return response
        except BaseException:
            had_exception = True
            raise
        finally:
            self._finish(request, trace, request_id, status_code, had_exception)

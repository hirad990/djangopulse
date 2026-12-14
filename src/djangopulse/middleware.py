from __future__ import annotations

import hashlib
import random
import re
import secrets
import threading
from collections import Counter
from contextlib import ExitStack
from time import perf_counter
from typing import Any, Callable

from asgiref.sync import iscoroutinefunction, markcoroutinefunction
from django.db import connections

from .conf import get_config
from .store import PulseEvent, store


_LITERAL_RE = re.compile(r"'(?:''|[^'])*'|\b\d+(?:\.\d+)?\b")


class _RequestTrace:
    def __init__(self) -> None:
        self.started_at = perf_counter()
        self.query_count = 0
        self.query_time_ms = 0.0
        self.duplicate_queries = 0
        self.db_alias_counts: Counter[str] = Counter()
        self.query_fingerprints: Counter[str] = Counter()
        self._lock = threading.Lock()

    @staticmethod
    def _fingerprint(sql: str) -> str:
        # Keep only a digest of a normalized query shape; never retain SQL or bound values.
        normalized = " ".join(_LITERAL_RE.sub("?", sql).lower().split())
        return hashlib.blake2s(normalized.encode("utf-8", "replace"), digest_size=8).hexdigest()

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
            connection = context.get("connection")
            alias = str(getattr(connection, "alias", "default"))
            fingerprint = self._fingerprint(sql)
            with self._lock:
                self.query_count += 1
                self.query_time_ms += elapsed
                self.db_alias_counts[alias] += 1
                self.query_fingerprints[fingerprint] += 1
                if self.query_fingerprints[fingerprint] > 1:
                    self.duplicate_queries += 1

    def query_metrics(self) -> tuple[int, float, int, dict[str, int], tuple[str, ...]]:
        with self._lock:
            fingerprints = tuple(
                key for key, _ in self.query_fingerprints.most_common(20)
            )
            return (
                self.query_count,
                self.query_time_ms,
                self.duplicate_queries,
                dict(self.db_alias_counts),
                fingerprints,
            )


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
        response: Any = None,
        exception_type: str = "",
    ) -> None:
        if getattr(request, "_djangopulse_ignore", False):
            return

        duration_ms = (perf_counter() - trace.started_at) * 1000
        query_count, query_time_ms, duplicates, aliases, fingerprints = trace.query_metrics()
        match = getattr(request, "resolver_match", None)
        named_route = getattr(request, "_djangopulse_name", "")
        route = named_route or getattr(match, "route", None) or getattr(match, "view_name", None)
        if not route:
            # Avoid storing unresolved raw paths, which can contain user-controlled identifiers.
            route = "unresolved"

        content_type = ""
        response_bytes = 0
        if response is not None:
            content_type = str(getattr(response, "get", lambda *_: "")("Content-Type", ""))
            try:
                if getattr(response, "streaming", False):
                    response_bytes = int(response.get("Content-Length", 0) or 0)
                else:
                    response_bytes = len(response.content)
            except (AttributeError, TypeError, ValueError):
                response_bytes = 0

        secure = False
        try:
            secure = bool(request.is_secure())
        except (AttributeError, TypeError):
            pass

        ajax = False
        try:
            ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
        except (AttributeError, TypeError):
            pass

        store.record(
            PulseEvent.create(
                request_id=request_id,
                method=getattr(request, "method", "UNKNOWN"),
                route=str(route),
                view_name=str(getattr(match, "view_name", "") or ""),
                status_code=status_code,
                duration_ms=duration_ms,
                query_count=query_count,
                query_time_ms=query_time_ms,
                slow=duration_ms >= self.config.slow_request_ms,
                exception=had_exception,
                exception_type=exception_type,
                is_ajax=ajax,
                is_secure=secure,
                response_bytes=response_bytes,
                content_type=content_type,
                duplicate_queries=duplicates,
                db_alias_counts=aliases,
                query_fingerprints=fingerprints,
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
        error_type = ""
        response = None
        try:
            with self._query_stack(trace):
                response = self.get_response(request)
            status_code = int(getattr(response, "status_code", 200))
            if self.config.add_response_header and hasattr(response, "__setitem__"):
                response["X-DjangoPulse-ID"] = request_id
            return response
        except BaseException as exc:
            had_exception = True
            error_type = type(exc).__name__
            raise
        finally:
            self._finish(request, trace, request_id, status_code, had_exception, response, error_type)

    async def __acall__(self, request: Any) -> Any:
        if not self._should_track(request):
            return await self.get_response(request)

        trace = _RequestTrace()
        request_id = secrets.token_hex(8)
        request._djangopulse_id = request_id
        status_code = 500
        had_exception = False
        error_type = ""
        response = None
        try:
            with self._query_stack(trace):
                response = await self.get_response(request)
            status_code = int(getattr(response, "status_code", 200))
            if self.config.add_response_header and hasattr(response, "__setitem__"):
                response["X-DjangoPulse-ID"] = request_id
            return response
        except BaseException as exc:
            had_exception = True
            error_type = type(exc).__name__
            raise
        finally:
            self._finish(request, trace, request_id, status_code, had_exception, response, error_type)

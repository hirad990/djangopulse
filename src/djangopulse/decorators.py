from __future__ import annotations

import inspect
from contextlib import contextmanager
from functools import wraps
from time import perf_counter
from typing import Any, Callable, Iterator, TypeVar, cast

from .store import store

F = TypeVar("F", bound=Callable[..., Any])


def pulse_ignore(view: F) -> F:
    """Exclude a sync or async Django view from request metrics."""
    if inspect.iscoroutinefunction(view):
        @wraps(view)
        async def async_wrapper(request: Any, *args: Any, **kwargs: Any) -> Any:
            request._djangopulse_ignore = True
            return await view(request, *args, **kwargs)
        return cast(F, async_wrapper)

    @wraps(view)
    def wrapper(request: Any, *args: Any, **kwargs: Any) -> Any:
        request._djangopulse_ignore = True
        return view(request, *args, **kwargs)
    return cast(F, wrapper)


def pulse_name(name: str) -> Callable[[F], F]:
    """Assign a stable, readable route label to a Django view."""
    label = str(name).strip()[:120]
    if not label:
        raise ValueError("pulse_name requires a non-empty label.")

    def decorator(view: F) -> F:
        if inspect.iscoroutinefunction(view):
            @wraps(view)
            async def async_wrapper(request: Any, *args: Any, **kwargs: Any) -> Any:
                request._djangopulse_name = label
                return await view(request, *args, **kwargs)
            return cast(F, async_wrapper)

        @wraps(view)
        def wrapper(request: Any, *args: Any, **kwargs: Any) -> Any:
            request._djangopulse_name = label
            return view(request, *args, **kwargs)
        return cast(F, wrapper)
    return decorator


@contextmanager
def timer(name: str) -> Iterator[None]:
    """Measure a block of application code and expose it in custom metrics."""
    started = perf_counter()
    failed = False
    try:
        yield
    except BaseException:
        failed = True
        raise
    finally:
        store.record_span(name, (perf_counter() - started) * 1000, failed=failed)


def measure(name: str) -> Callable[[F], F]:
    """Measure a sync or async function without recording its arguments or result."""
    label = str(name).strip()[:120]
    if not label:
        raise ValueError("measure requires a non-empty label.")

    def decorator(function: F) -> F:
        if inspect.iscoroutinefunction(function):
            @wraps(function)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                started = perf_counter()
                failed = False
                try:
                    return await function(*args, **kwargs)
                except BaseException:
                    failed = True
                    raise
                finally:
                    store.record_span(label, (perf_counter() - started) * 1000, failed=failed)
            return cast(F, async_wrapper)

        @wraps(function)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            started = perf_counter()
            failed = False
            try:
                return function(*args, **kwargs)
            except BaseException:
                failed = True
                raise
            finally:
                store.record_span(label, (perf_counter() - started) * 1000, failed=failed)
        return cast(F, wrapper)
    return decorator

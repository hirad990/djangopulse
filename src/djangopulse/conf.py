from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


@dataclass(frozen=True, slots=True)
class PulseConfig:
    enabled: bool = True
    slow_request_ms: float = 500.0
    sample_rate: float = 1.0
    max_events: int = 2000
    track_queries: bool = True
    excluded_path_prefixes: tuple[str, ...] = ("/__pulse__/",)
    add_response_header: bool = True
    apdex_t_ms: float = 500.0


def get_config() -> PulseConfig:
    """Build validated configuration from settings.DJANGOPULSE."""
    raw: Any = getattr(settings, "DJANGOPULSE", {})
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ImproperlyConfigured("DJANGOPULSE must be a dictionary.")

    try:
        sample_rate = float(raw.get("SAMPLE_RATE", 1.0))
        slow_request_ms = float(raw.get("SLOW_REQUEST_MS", 500.0))
        max_events = int(raw.get("MAX_EVENTS", 2000))
        apdex_t_ms = float(raw.get("APDEX_T_MS", 500.0))
    except (TypeError, ValueError) as exc:
        raise ImproperlyConfigured("Invalid numeric value in DJANGOPULSE settings.") from exc

    if not isfinite(sample_rate) or not 0.0 <= sample_rate <= 1.0:
        raise ImproperlyConfigured("DJANGOPULSE['SAMPLE_RATE'] must be between 0.0 and 1.0.")
    if not isfinite(slow_request_ms) or slow_request_ms < 0:
        raise ImproperlyConfigured("DJANGOPULSE['SLOW_REQUEST_MS'] cannot be negative.")
    if max_events < 1:
        raise ImproperlyConfigured("DJANGOPULSE['MAX_EVENTS'] must be at least 1.")
    if not isfinite(apdex_t_ms) or apdex_t_ms <= 0:
        raise ImproperlyConfigured("DJANGOPULSE['APDEX_T_MS'] must be greater than zero.")

    excluded = raw.get("EXCLUDED_PATH_PREFIXES", ())
    if isinstance(excluded, str) or not isinstance(excluded, (list, tuple)):
        raise ImproperlyConfigured(
            "DJANGOPULSE['EXCLUDED_PATH_PREFIXES'] must be a list or tuple of strings."
        )
    if not all(isinstance(item, str) for item in excluded):
        raise ImproperlyConfigured("Every excluded path prefix must be a string.")

    return PulseConfig(
        enabled=bool(raw.get("ENABLED", True)),
        slow_request_ms=slow_request_ms,
        sample_rate=sample_rate,
        max_events=max_events,
        track_queries=bool(raw.get("TRACK_QUERIES", True)),
        excluded_path_prefixes=tuple(dict.fromkeys(("/__pulse__/", *excluded))),
        add_response_header=bool(raw.get("ADD_RESPONSE_HEADER", True)),
        apdex_t_ms=apdex_t_ms,
    )

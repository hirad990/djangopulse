from __future__ import annotations

import platform
import secrets
from typing import Any

import django
from django.conf import settings
from django.core.cache import caches
from django.db import connections
from django.utils import timezone


def collect_environment() -> dict[str, Any]:
    """Return useful project metadata while deliberately omitting secret values."""
    databases = getattr(settings, "DATABASES", {}) or {}
    cache_settings = getattr(settings, "CACHES", {}) or {}
    templates = getattr(settings, "TEMPLATES", ()) or ()
    storage_settings = getattr(settings, "STORAGES", {}) or {}
    return {
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "django_version": django.get_version(),
        "debug": bool(settings.DEBUG),
        "settings_module": getattr(settings, "SETTINGS_MODULE", ""),
        "timezone": str(getattr(settings, "TIME_ZONE", "")),
        "language": str(getattr(settings, "LANGUAGE_CODE", "")),
        "use_timezone": bool(getattr(settings, "USE_TZ", False)),
        "root_urlconf": str(getattr(settings, "ROOT_URLCONF", "")),
        "installed_apps": list(getattr(settings, "INSTALLED_APPS", ())),
        "middleware": list(getattr(settings, "MIDDLEWARE", ())),
        "databases": [
            {"alias": str(alias), "engine": str(config.get("ENGINE", ""))}
            for alias, config in databases.items()
        ],
        "caches": [
            {"alias": str(alias), "backend": str(config.get("BACKEND", ""))}
            for alias, config in cache_settings.items()
        ],
        "template_engines": [
            {"backend": str(config.get("BACKEND", "")), "app_dirs": bool(config.get("APP_DIRS", False))}
            for config in templates
        ],
        "email_backend": str(getattr(settings, "EMAIL_BACKEND", "")),
        "default_storage": str(storage_settings.get("default", {}).get("BACKEND", "")),
        "staticfiles_installed": any(
            str(item).startswith("django.contrib.staticfiles")
            for item in getattr(settings, "INSTALLED_APPS", ())
        ),
        "static_url_configured": bool(getattr(settings, "STATIC_URL", "")),
        "media_url_configured": bool(getattr(settings, "MEDIA_URL", "")),
    }


def _check(code: str, category: str, status: str, message: str) -> dict[str, str]:
    return {"code": code, "category": category, "status": status, "message": message}


def run_diagnostics(*, probe: bool = False) -> dict[str, Any]:
    """Run non-destructive configuration checks; optional probes touch DB/cache only."""
    checks: list[dict[str, str]] = []
    apps = tuple(getattr(settings, "INSTALLED_APPS", ()))
    middleware = tuple(getattr(settings, "MIDDLEWARE", ()))
    app_ready = any(item == "djangopulse" or item.startswith("djangopulse.") for item in apps)
    middleware_ready = "djangopulse.middleware.PulseMiddleware" in middleware
    checks.append(_check("pulse_app", "setup", "ok" if app_ready else "error",
                         "DjangoPulse is registered in INSTALLED_APPS." if app_ready
                         else "Add djangopulse to INSTALLED_APPS."))
    checks.append(_check("pulse_middleware", "setup", "ok" if middleware_ready else "error",
                         "PulseMiddleware is configured." if middleware_ready
                         else "Add PulseMiddleware to MIDDLEWARE."))

    secret_configured = bool(getattr(settings, "SECRET_KEY", ""))
    checks.append(_check("secret_key", "security", "ok" if secret_configured else "error",
                         "SECRET_KEY is configured." if secret_configured else "SECRET_KEY is empty."))
    debug = bool(settings.DEBUG)
    checks.append(_check("debug_mode", "security", "warning" if debug else "ok",
                         "DEBUG is enabled; keep this limited to development."
                         if debug else "DEBUG is disabled."))
    allowed_hosts = list(getattr(settings, "ALLOWED_HOSTS", ()) or ())
    wildcard_hosts = "*" in allowed_hosts
    checks.append(_check("allowed_hosts", "security",
                         "warning" if wildcard_hosts or not allowed_hosts else "ok",
                         "ALLOWED_HOSTS contains a wildcard." if wildcard_hosts
                         else ("ALLOWED_HOSTS is configured." if allowed_hosts else "ALLOWED_HOSTS is empty.")))

    security_middleware = "django.middleware.security.SecurityMiddleware" in middleware
    checks.append(_check("security_middleware", "security",
                         "ok" if security_middleware else ("warning" if not debug else "info"),
                         "SecurityMiddleware is enabled." if security_middleware
                         else "Consider enabling SecurityMiddleware for deployed applications."))
    for code, path, title in (
        ("session_middleware", "django.contrib.sessions.middleware.SessionMiddleware", "SessionMiddleware"),
        ("csrf_middleware", "django.middleware.csrf.CsrfViewMiddleware", "CsrfViewMiddleware"),
        ("auth_middleware", "django.contrib.auth.middleware.AuthenticationMiddleware", "AuthenticationMiddleware"),
    ):
        present = path in middleware
        checks.append(_check(code, "middleware", "ok" if present else "warning",
                             f"{title} is configured." if present else f"{title} is not configured."))

    database_aliases = list((getattr(settings, "DATABASES", {}) or {}).keys())
    if not database_aliases:
        checks.append(_check("database_config", "database", "error", "No database aliases are configured."))
    elif not probe:
        checks.append(_check("database_probe", "database", "info",
                             "Database connectivity probe skipped; rerun with --probe."))
    else:
        for alias in database_aliases:
            try:
                with connections[alias].cursor() as cursor:
                    cursor.execute("SELECT 1")
                    cursor.fetchone()
                checks.append(_check(f"database_{alias}", "database", "ok",
                                     f"Database alias '{alias}' accepted a simple connectivity query."))
            except Exception as exc:
                checks.append(_check(f"database_{alias}", "database", "error",
                                     f"Database alias '{alias}' probe failed ({type(exc).__name__})."))

    cache_aliases = list((getattr(settings, "CACHES", {}) or {}).keys())
    if not cache_aliases:
        checks.append(_check("cache_config", "cache", "warning", "No cache aliases are configured."))
    elif not probe:
        checks.append(_check("cache_probe", "cache", "info",
                             "Cache connectivity probe skipped; rerun with --probe."))
    else:
        for alias in cache_aliases:
            key = f"djangopulse:probe:{secrets.token_hex(8)}"
            try:
                cache = caches[alias]
                cache.set(key, "ok", timeout=10)
                passed = cache.get(key) == "ok"
                checks.append(_check(f"cache_{alias}", "cache", "ok" if passed else "error",
                                     f"Cache alias '{alias}' read/write probe {'passed' if passed else 'failed'}."))
            except Exception as exc:
                checks.append(_check(f"cache_{alias}", "cache", "error",
                                     f"Cache alias '{alias}' probe failed ({type(exc).__name__})."))
            finally:
                try:
                    caches[alias].delete(key)
                except Exception:
                    pass

    email_backend = getattr(settings, "EMAIL_BACKEND", "")
    checks.append(_check("email_backend", "integrations", "ok" if email_backend else "warning",
                         "Email backend is configured; no email was sent." if email_backend
                         else "Email backend is not configured."))
    staticfiles_enabled = any(str(item).startswith("django.contrib.staticfiles") for item in apps)
    checks.append(_check("staticfiles", "assets", "ok" if staticfiles_enabled else "warning",
                         "django.contrib.staticfiles is installed." if staticfiles_enabled
                         else "django.contrib.staticfiles is not installed."))

    if not getattr(settings, "ROOT_URLCONF", None):
        checks.append(_check("root_urlconf", "routing", "error", "ROOT_URLCONF is not configured."))
    else:
        checks.append(_check("root_urlconf", "routing", "ok", "ROOT_URLCONF is configured."))
    try:
        checks.append(_check("timezone", "configuration", "ok",
                             f"Active timezone: {timezone.get_current_timezone_name()}."))
    except Exception:
        checks.append(_check("timezone", "configuration", "warning", "Could not read the active timezone."))

    counts = {status: sum(item["status"] == status for item in checks)
              for status in ("ok", "info", "warning", "error")}
    overall = "error" if counts["error"] else ("warning" if counts["warning"] else "ok")
    return {"status": overall, "counts": counts, "checks": checks, "probed": bool(probe)}


def collect_routes() -> list[dict[str, str]]:
    """List named and unnamed URL patterns without resolving request-specific values."""
    from django.urls import get_resolver

    routes: list[dict[str, str]] = []

    def walk(patterns: Any, prefix: str = "") -> None:
        for item in patterns:
            route = prefix + str(item.pattern)
            nested = getattr(item, "url_patterns", None)
            if nested is not None:
                walk(nested, route)
            else:
                callback = getattr(item, "callback", None)
                routes.append({
                    "route": route,
                    "name": str(getattr(item, "name", "") or ""),
                    "view": str(getattr(callback, "__qualname__", "") or ""),
                })

    walk(get_resolver().url_patterns)
    return routes

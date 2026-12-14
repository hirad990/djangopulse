from __future__ import annotations

import csv
from io import StringIO

from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .conf import get_config
from .diagnostics import collect_environment, collect_routes, run_diagnostics
from .features import FEATURE_COUNT
from .store import store


def _allowed(request: HttpRequest) -> bool:
    if settings.DEBUG:
        return True
    user = getattr(request, "user", None)
    return bool(user and user.is_authenticated and user.is_staff)


def _forbidden() -> HttpResponseForbidden:
    return HttpResponseForbidden(
        "DjangoPulse endpoints are restricted to DEBUG or authenticated staff users."
    )


@require_GET
@never_cache
def dashboard(request: HttpRequest) -> HttpResponse:
    if not _allowed(request):
        return _forbidden()
    return render(request, "djangopulse/dashboard.html", {"feature_count": FEATURE_COUNT})


@require_GET
@never_cache
def metrics(request: HttpRequest) -> HttpResponse:
    if not _allowed(request):
        return _forbidden()
    config = get_config()
    return JsonResponse(store.snapshot(apdex_t_ms=config.apdex_t_ms))


@require_GET
@never_cache
def health(request: HttpRequest) -> HttpResponse:
    if not _allowed(request):
        return _forbidden()
    return JsonResponse(run_diagnostics(probe=False))


@require_GET
@never_cache
def environment(request: HttpRequest) -> HttpResponse:
    if not _allowed(request):
        return _forbidden()
    return JsonResponse(collect_environment())


@require_GET
@never_cache
def routes(request: HttpRequest) -> HttpResponse:
    if not _allowed(request):
        return _forbidden()
    items = collect_routes()
    return JsonResponse({"count": len(items), "routes": items})


@require_GET
@never_cache
def export_csv(request: HttpRequest) -> HttpResponse:
    if not _allowed(request):
        return _forbidden()

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["timestamp", "request_id", "method", "route", "status_code",
         "duration_ms", "query_count", "query_time_ms", "slow",
         "exception", "exception_type", "response_bytes", "content_type"]
    )
    for event in store.events():
        writer.writerow(
            [
                event.timestamp, event.request_id, event.method, event.route,
                event.status_code, event.duration_ms, event.query_count,
                event.query_time_ms, event.slow, event.exception,
                event.exception_type, event.response_bytes, event.content_type,
            ]
        )

    response = HttpResponse(output.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="djangopulse-requests.csv"'
    response["Cache-Control"] = "no-store"
    return response

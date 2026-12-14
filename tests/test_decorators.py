import asyncio

import pytest
from django.http import HttpResponse
from django.test import RequestFactory

from djangopulse import measure, pulse_ignore, pulse_name, timer
from djangopulse.middleware import PulseMiddleware
from djangopulse.store import store


def test_timer_records_success_and_failure():
    with timer("catalog.rebuild"):
        pass
    with pytest.raises(RuntimeError):
        with timer("catalog.failed"):
            raise RuntimeError("private message")
    metrics = {item["name"]: item for item in store.snapshot()["custom_metrics"]}
    assert metrics["catalog.rebuild"]["count"] == 1
    assert metrics["catalog.failed"]["failures"] == 1


def test_measure_supports_sync_functions():
    @measure("invoice.calculate")
    def calculate(value):
        return value * 2

    assert calculate(21) == 42
    assert store.snapshot()["custom_metrics"][0]["name"] == "invoice.calculate"


def test_measure_supports_async_functions():
    @measure("report.async")
    async def report():
        return "ok"

    assert asyncio.run(report()) == "ok"
    assert store.snapshot()["custom_metrics"][0]["name"] == "report.async"


def test_pulse_name_overrides_route_label():
    @pulse_name("catalog.product_detail")
    def view(request):
        return HttpResponse("ok")

    PulseMiddleware(view)(RequestFactory().get("/product/123/"))
    assert store.events()[-1].route == "catalog.product_detail"


def test_pulse_ignore_skips_view_event():
    @pulse_ignore
    def view(request):
        return HttpResponse("ok")

    PulseMiddleware(view)(RequestFactory().get("/internal-health/"))
    assert store.events() == []


def test_pulse_ignore_supports_async_views():
    @pulse_ignore
    async def view(request):
        return HttpResponse("ok")

    response = asyncio.run(PulseMiddleware(view)(RequestFactory().get("/internal-health/")))
    assert response.status_code == 200
    assert store.events() == []

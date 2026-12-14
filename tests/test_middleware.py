import asyncio

import pytest
from django.db import connection
from django.http import HttpResponse
from django.test import RequestFactory, override_settings
from django.urls import resolve

from djangopulse.middleware import PulseMiddleware
from djangopulse.store import store


def test_middleware_records_request_and_response_header():
    request = RequestFactory().get("/hello/7/?token=must-not-be-recorded")
    request.resolver_match = resolve("/hello/7/")
    middleware = PulseMiddleware(lambda req: HttpResponse("ok", status=201))
    response = middleware(request)
    event = store.events()[-1]
    assert response.status_code == 201
    assert response["X-DjangoPulse-ID"] == request._djangopulse_id
    assert event.method == "GET"
    assert event.route == "hello/<int:pk>/"
    assert event.status_code == 201
    assert event.duration_ms >= 0
    assert "token" not in event.route


def test_middleware_records_server_errors_when_view_raises():
    request = RequestFactory().get("/broken/")

    def broken(_request):
        raise RuntimeError("boom")

    middleware = PulseMiddleware(broken)
    with pytest.raises(RuntimeError):
        middleware(request)
    event = store.events()[-1]
    assert event.status_code == 500
    assert event.exception is True


@pytest.mark.django_db
def test_query_wrapper_counts_database_executions():
    request = RequestFactory().get("/db/")

    def response(_request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return HttpResponse("ok")

    PulseMiddleware(response)(request)
    assert store.events()[-1].query_count == 1


def test_excluded_path_is_not_recorded():
    with override_settings(DJANGOPULSE={"EXCLUDED_PATH_PREFIXES": ["/health/"]}):
        middleware = PulseMiddleware(lambda req: HttpResponse("ok"))
        middleware(RequestFactory().get("/health/ready/"))
    assert store.events() == []


def test_zero_sample_rate_disables_collection():
    with override_settings(DJANGOPULSE={"SAMPLE_RATE": 0}):
        middleware = PulseMiddleware(lambda req: HttpResponse("ok"))
        middleware(RequestFactory().get("/hello/"))
    assert store.events() == []


@pytest.mark.django_db
def test_disabled_query_tracking_does_not_wrap_database():
    with override_settings(DJANGOPULSE={"TRACK_QUERIES": False}):
        def response(_request):
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            return HttpResponse("ok")

        PulseMiddleware(response)(RequestFactory().get("/db/"))
    assert store.events()[-1].query_count == 0


def test_async_view_is_supported():
    async def response(_request):
        await asyncio.sleep(0)
        return HttpResponse("async")

    middleware = PulseMiddleware(response)
    result = asyncio.run(middleware(RequestFactory().get("/async/")))
    assert result.status_code == 200
    assert store.events()[-1].status_code == 200


def test_slow_threshold_is_applied():
    with override_settings(DJANGOPULSE={"SLOW_REQUEST_MS": 0}):
        PulseMiddleware(lambda req: HttpResponse("ok"))(RequestFactory().get("/slow/"))
    assert store.events()[-1].slow is True

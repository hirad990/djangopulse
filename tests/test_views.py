import json
from types import SimpleNamespace

from django.test import RequestFactory, override_settings

from djangopulse import views
from djangopulse.store import PulseEvent, store


def test_dashboard_renders_in_debug_mode():
    with override_settings(DEBUG=True):
        response = views.dashboard(RequestFactory().get("/__pulse__/"))
    assert response.status_code == 200
    assert b"DjangoPulse" in response.content
    assert b"Recent requests" in response.content


def test_dashboard_is_forbidden_for_non_staff_in_production():
    request = RequestFactory().get("/__pulse__/")
    request.user = SimpleNamespace(is_authenticated=True, is_staff=False)
    with override_settings(DEBUG=False):
        response = views.dashboard(request)
    assert response.status_code == 403


def test_staff_can_access_dashboard_in_production():
    request = RequestFactory().get("/__pulse__/")
    request.user = SimpleNamespace(is_authenticated=True, is_staff=True)
    with override_settings(DEBUG=False):
        response = views.dashboard(request)
    assert response.status_code == 200


def test_metrics_endpoint_returns_json_snapshot():
    store.record(
        PulseEvent.create(
            request_id="abc",
            method="GET",
            route="health/",
            status_code=200,
            duration_ms=12,
            query_count=1,
            query_time_ms=2,
            slow=False,
            exception=False,
        )
    )
    with override_settings(DEBUG=True):
        response = views.metrics(RequestFactory().get("/__pulse__/api/metrics/"))
    assert response.status_code == 200
    assert json.loads(response.content)["summary"]["requests"] == 1


def test_metrics_endpoint_is_forbidden_for_anonymous_users_in_production():
    request = RequestFactory().get("/__pulse__/api/metrics/")
    request.user = SimpleNamespace(is_authenticated=False, is_staff=False)
    with override_settings(DEBUG=False):
        response = views.metrics(request)
    assert response.status_code == 403

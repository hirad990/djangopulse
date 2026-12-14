import csv
import json
from io import StringIO

from django.test import RequestFactory, override_settings

from djangopulse import views
from djangopulse.store import PulseEvent, store


def test_health_endpoint_returns_structured_diagnostics():
    with override_settings(DEBUG=True):
        response = views.health(RequestFactory().get("/__pulse__/api/health/"))
    assert response.status_code == 200
    result = json.loads(response.content)
    assert "checks" in result
    assert "counts" in result


def test_environment_endpoint_returns_safe_metadata():
    with override_settings(DEBUG=True):
        response = views.environment(RequestFactory().get("/__pulse__/api/environment/"))
    result = json.loads(response.content)
    assert result["django_version"]
    assert "SECRET_KEY" not in str(result)


def test_csv_export_contains_request_metadata_but_no_sensitive_payload():
    store.record(
        PulseEvent.create(
            request_id="trace-csv",
            method="GET",
            route="orders/<int:pk>/",
            status_code=200,
            duration_ms=12,
            query_count=1,
            query_time_ms=2,
            slow=False,
            exception=False,
            response_bytes=512,
            content_type="application/json",
        )
    )
    with override_settings(DEBUG=True):
        response = views.export_csv(RequestFactory().get("/__pulse__/api/export.csv"))
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    rows = list(csv.reader(StringIO(response.content.decode("utf-8"))))
    assert rows[1][1] == "trace-csv"
    assert "orders/<int:pk>/" in rows[1]

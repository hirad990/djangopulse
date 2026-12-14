from django.test import override_settings

from djangopulse.diagnostics import collect_environment, collect_routes, run_diagnostics


def test_diagnostics_report_setup_and_security_checks():
    result = run_diagnostics()
    codes = {item["code"] for item in result["checks"]}
    assert "pulse_app" in codes
    assert "pulse_middleware" in codes
    assert "secret_key" in codes
    assert "security_middleware" in codes
    assert result["probed"] is False


def test_environment_does_not_expose_secret_key():
    environment = collect_environment()
    assert environment["django_version"]
    assert environment["python_version"]
    assert "secret_key" not in environment
    assert "SECRET_KEY" not in str(environment)


def test_diagnostics_warn_on_debug_and_wildcard_hosts():
    with override_settings(DEBUG=True, ALLOWED_HOSTS=["*"]):
        result = run_diagnostics()
    statuses = {item["code"]: item["status"] for item in result["checks"]}
    assert statuses["debug_mode"] == "warning"
    assert statuses["allowed_hosts"] == "warning"


def test_route_inventory_lists_project_url_patterns():
    routes = collect_routes()
    assert any(item["route"] == "hello/<int:pk>/" for item in routes)

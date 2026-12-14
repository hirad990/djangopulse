# DjangoPulse ⚡

**A live developer cockpit for Django applications.**

DjangoPulse combines privacy-first request observability, database query insights, project diagnostics, URL inspection, custom code timers, and a live dashboard. Version 0.2.0 expands the original request monitor into a toolkit with **100+ built-in metrics, checks, and developer conveniences**.

> Metrics stay in a bounded in-memory buffer in each application process. This is a developer/operations aid, not a replacement for production APM or centralized monitoring.

## Install

~~~bash
pip install --upgrade glide-django-pulse
~~~

## Quick setup

Add the app and middleware to settings.py:

~~~python
INSTALLED_APPS = [
    # ...
    "djangopulse",
]

MIDDLEWARE = [
    # Keep it early enough to measure most of the request stack.
    "djangopulse.middleware.PulseMiddleware",
    # ...
]

DJANGOPULSE = {
    "ENABLED": True,
    "SLOW_REQUEST_MS": 500,
    "SAMPLE_RATE": 1.0,
    "MAX_EVENTS": 2000,
    "TRACK_QUERIES": True,
    "APDEX_T_MS": 500,
    "EXCLUDED_PATH_PREFIXES": ["/static/", "/media/", "/health/"],
    "ADD_RESPONSE_HEADER": True,
}
~~~

Add the dashboard URLs to the root urls.py:

~~~python
from django.urls import include, path

urlpatterns = [
    # ...
    path("__pulse__/", include("djangopulse.urls")),
]
~~~

Run the app and open **/__pulse__/**.

## What's included in 0.2.0

### Request and endpoint intelligence
- Request totals, averages, minimum/maximum, median, P50, P75, P90, P95 and P99 latency.
- Error and slow-request counts/rates, HTTP method and status distributions, response content types, AJAX/HTTPS counts, response sizes, and request correlation IDs.
- Endpoint-level volume, average/min/max/P50/P95 latency, errors, slow requests, query totals, and database time.
- Five-minute traffic/error/latency buckets for the last hour, plus 60-second / 5-minute / 15-minute / hourly request counts.
- Apdex score with a configurable threshold.
- Recent and slowest individual request lists.

### Database intelligence
- Query counts and execution time using Django's synchronous execute_wrapper.
- Counts and timings by database alias.
- Repeated query-shape detection and hashed query fingerprints. Raw SQL and parameter values are never stored.
- Query count and query time grouped by endpoint.

### Custom code timings

Measure an arbitrary block:

~~~python
from djangopulse import timer

def rebuild_catalog():
    with timer("catalog.rebuild"):
        # Your application work
        ...
~~~

Measure synchronous or asynchronous functions:

~~~python
from djangopulse import measure

@measure("billing.calculate_invoice")
def calculate_invoice(order):
    ...

@measure("reports.generate_async")
async def generate_report():
    ...
~~~

Give a view a stable label or exclude it:

~~~python
from djangopulse import pulse_ignore, pulse_name

@pulse_name("catalog.product_detail")
def product_detail(request, product_id):
    ...

@pulse_ignore
def internal_health_probe(request):
    ...
~~~

Custom timings appear in the dashboard and metrics API. Function arguments and return values are not recorded.

### Diagnostics and developer commands

~~~bash
# Basic setup and configuration report
python manage.py pulse

# Run configuration/security checks
python manage.py pulse --doctor

# Also run a SELECT 1 database probe and a temporary cache read/write probe
python manage.py pulse --doctor --probe

# Inspect URL patterns
python manage.py pulse --routes

# Machine-readable report
python manage.py pulse --doctor --probe --routes --json
~~~

The database probe executes only a simple read query. The cache probe uses a random temporary key and deletes it afterward. No email is sent. A separate management-command process cannot inspect another server worker's in-memory request buffer.

### Built-in endpoints

Assuming you mount DjangoPulse at /__pulse__/:

| Endpoint | Purpose |
| --- | --- |
| /__pulse__/ | Live dashboard |
| /__pulse__/api/metrics/ | Aggregated request/database metrics |
| /__pulse__/api/health/ | Configuration and security checks (no connectivity probes) |
| /__pulse__/api/environment/ | Safe framework/project metadata |
| /__pulse__/api/routes/ | URL pattern inventory |
| /__pulse__/api/export.csv | Download recent request events as CSV |

All dashboard and API endpoints are restricted to DEBUG mode or authenticated staff users. Do not expose them publicly. Put production access behind staff authentication and your normal network controls.

## Configuration

All settings are optional under DJANGOPULSE.

| Setting | Default | Description |
| --- | ---: | --- |
| ENABLED | True | Master switch for request collection. |
| SLOW_REQUEST_MS | 500 | Threshold at which a request is marked slow. |
| SAMPLE_RATE | 1.0 | Fraction of requests to collect, from 0.0 to 1.0. |
| MAX_EVENTS | 2000 | Maximum recent events retained per process. |
| TRACK_QUERIES | True | Count/time database executions and query shapes. |
| APDEX_T_MS | 500 | Apdex satisfied threshold in milliseconds. |
| EXCLUDED_PATH_PREFIXES | ["/__pulse__/"] | Additional paths to skip. The dashboard path is always excluded by default. |
| ADD_RESPONSE_HEADER | True | Add an X-DjangoPulse-ID response header. |

## Privacy model

DjangoPulse intentionally does **not** persist request bodies, query-string values, cookies, raw headers, client IP addresses, user IDs, SQL text, SQL parameters, or exception messages. It stores a generated request ID, route label, method/status, timings, a few boolean request traits, response size/content type, exception class name, and hashed normalized query shapes.

The environment endpoint reports framework configuration names and backend classes, not database passwords, API keys, secret values, or connection strings. Treat all diagnostics as operational metadata and keep them behind staff access.

## Limitations

- Events and custom timings are held in memory separately in each process. Restarting a worker clears its buffer; multi-worker deployments do not share data.
- Database query instrumentation measures synchronous Django connection executions. Work dispatched to separate async worker connections may not be included.
- Streaming response size is taken from Content-Length when present; streamed body bytes are not consumed or buffered.
- Cache and database connectivity tests run only when explicitly requested with --probe.
- This is not a distributed tracing system, profiler, or APM replacement.

## Development

~~~bash
python -m venv .venv
.venv\Scripts\activate  # Windows
python -m pip install -e ".[test,dev]"
pytest
ruff check .
python -m build
python -m twine check dist/*
~~~

## Release

Update the matching version in pyproject.toml and src/djangopulse/__init__.py, commit, then push a version tag such as v0.2.0. GitHub Actions runs the test matrix, builds both distribution formats, validates them, and publishes with PyPI Trusted Publishing (OIDC).

## License

MIT. See LICENSE.

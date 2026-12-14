# DjangoPulse ⚡

**A tiny performance pulse for your Django app.**

DjangoPulse gives you a live, local view of request latency, slow requests, server errors, and database query activity — without shipping your application data to a third party.

> Early preview: 0.1.0. Metrics are kept in a bounded, in-memory buffer in each application process.

## Features

- Request count, average latency, p50/p95 latency, status codes, and slow requests.
- Database execution counts and total query time for synchronous Django connections.
- Endpoint grouping by Django URL route.
- Auto-refreshing dark dashboard.
- Terminal setup check via python manage.py pulse.
- Configurable sampling and bounded memory.
- No request bodies, query-string values, cookies, headers, SQL text, or SQL parameters are stored.

## Install

~~~bash
pip install glide-django-pulse
~~~

## Setup

Add the app and middleware to settings.py:

~~~python
INSTALLED_APPS = [
    # ...
    "djangopulse",
]

MIDDLEWARE = [
    # ...
    "djangopulse.middleware.PulseMiddleware",
]

DJANGOPULSE = {
    "ENABLED": True,
    "SLOW_REQUEST_MS": 500,
    "SAMPLE_RATE": 1.0,
    "MAX_EVENTS": 2000,
    "TRACK_QUERIES": True,
    "EXCLUDED_PATH_PREFIXES": ["/static/", "/media/", "/health/"],
}
~~~

Add the dashboard URL to the root urls.py:

~~~python
from django.urls import include, path

urlpatterns = [
    # ...
    path("__pulse__/", include("djangopulse.urls")),
]
~~~

Run Django and open **/__pulse__/**.

## Access control

The dashboard and JSON endpoint are available only when DEBUG=True, or when the current user is authenticated and has is_staff=True. Do not make the dashboard public. For production, put it behind your normal staff authentication and network controls.

## Configuration

All settings are optional in DJANGOPULSE.

| Setting | Default | Description |
| --- | ---: | --- |
| ENABLED | True | Master switch for request collection. |
| SLOW_REQUEST_MS | 500 | Threshold at which a request is marked slow. |
| SAMPLE_RATE | 1.0 | Fraction of requests to collect, from 0.0 to 1.0. |
| MAX_EVENTS | 2000 | Maximum recent events retained per process. |
| TRACK_QUERIES | True | Count and time database executions. |
| EXCLUDED_PATH_PREFIXES | ["/__pulse__/"] | Additional paths to skip. The default dashboard path is always excluded. |
| ADD_RESPONSE_HEADER | True | Add an X-DjangoPulse-ID response header. |

## Terminal check

~~~bash
python manage.py pulse
~~~

This checks whether DjangoPulse is installed and wired into INSTALLED_APPS and MIDDLEWARE. Metrics are process-local, so a separate management-command process cannot inspect the live server process; use the dashboard for live metrics.

## Notes and limitations

- Metrics are stored in memory separately in each process. Restarting a worker clears its buffer. A future release may add pluggable shared storage.
- Query timing wraps Django database connections during the request. Synchronous ORM/database activity is measured; queries dispatched through separate async worker connections may not be included.
- Request duration measures time until the response object is returned, not streaming-response body delivery.
- Keep MAX_EVENTS bounded and choose a sampling rate appropriate for your traffic.
- This is an observability aid, not a tracing/APM replacement.

## Development

~~~bash
python -m venv .venv
.venv\Scripts\activate  # Windows
python -m pip install -e ".[test,dev]"
pytest
ruff check .
~~~

## License

MIT. See LICENSE.

## Publish with GitHub Actions

Releases are published through PyPI Trusted Publishing (OIDC). No long-lived PyPI API token is stored in GitHub.

### One-time setup

1. In GitHub, open **Settings → Environments** and create an environment named `pypi`. Add required reviewers / deployment protection if available.
2. On PyPI, open [Add a new publisher](https://pypi.org/manage/account/publishing/). Register a GitHub Actions publisher with:
   - PyPI project name: `glide-django-pulse`
   - Owner: `hirad990`
   - Repository: `djangopulse`
   - Workflow: `release.yml`
   - Environment: `pypi`
3. Confirm that the project name is available and the pending publisher is registered before creating the first release tag.

### Release

Update `version` in `pyproject.toml` and `src/djangopulse/__init__.py` to the same new version, commit the change, then push a matching tag:

~~~bash
git tag v0.1.0
git push origin v0.1.0
~~~

The release workflow runs the test matrix, builds and validates both distribution formats, then publishes them to PyPI. It only runs for tags beginning with `v`. A version already uploaded to PyPI cannot be uploaded again; use a new version for every release.


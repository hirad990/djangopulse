# Changelog

## 0.2.0 — Unreleased

- Expanded request analytics with latency percentiles, time-window counts, response metadata, error rates, Apdex, and endpoint rankings.
- Added per-database-alias counters, duplicate query-shape detection, and one-way query fingerprints without storing SQL text or parameters.
- Added bounded custom timing spans with sync/async function decorators and a context manager.
- Added pulse_ignore and pulse_name view decorators.
- Added environment, health, route-inventory, and CSV export endpoints.
- Added python manage.py pulse --doctor, --probe, --routes, and JSON reporting.
- Rebuilt the responsive dashboard with filtering, trend visualization, request distributions, custom timings, and project health.
- Added a 100+ item built-in feature catalogue and expanded documentation/tests.

## 0.1.0 — 2026-12-14

- Initial public preview.
- Request latency, status, slow-request, and database-query metrics.
- Bounded in-memory event store and sampling.
- Staff/DEBUG-protected local dashboard and JSON endpoint.
- Django management-command integration check.
- Test suite and GitHub Actions workflow.

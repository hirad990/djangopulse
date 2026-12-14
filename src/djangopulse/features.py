"""Public feature catalogue for the built-in DjangoPulse 0.2 toolkit."""

FEATURE_GROUPS = {
    "Request analytics": [
        "Total requests", "Recent request timeline", "Average request latency",
        "Minimum request latency", "Maximum request latency", "Median request latency",
        "P50 latency", "P75 latency", "P90 latency", "P95 latency", "P99 latency",
        "Slow request count", "Slow request percentage", "HTTP error count",
        "HTTP error percentage", "Exception type counts", "Requests by HTTP method",
        "Requests by exact status code", "Requests by status-code family",
        "Requests in the last minute", "Requests in the last five minutes",
        "Requests in the last fifteen minutes", "Requests in the last hour",
        "Requests by response content type", "AJAX request count", "HTTPS request count",
        "Response byte totals", "Average response size", "Request correlation IDs",
    ],
    "Endpoint intelligence": [
        "Endpoint inventory", "Endpoint request counts", "Endpoint average latency",
        "Endpoint minimum latency", "Endpoint maximum latency", "Endpoint P50 latency",
        "Endpoint P95 latency", "Endpoint error counts", "Endpoint error percentages",
        "Endpoint slow-request counts", "Endpoint query totals", "Endpoint average query count",
        "Endpoint database time", "Slowest endpoint ranking", "Top endpoint by traffic",
        "Top endpoint by errors", "Named-view analytics", "Custom route labels",
    ],
    "Database insights": [
        "Total database query count", "Total database execution time",
        "Average query execution time", "Average queries per request",
        "Duplicate query pattern detection", "Database alias breakdown",
        "Query-shape fingerprints", "Most frequent query-shape fingerprints",
        "Query count per endpoint", "Query time per endpoint",
        "Query-aware slow request context", "Synchronous Django execute-wrapper tracking",
    ],
    "Performance and custom timing": [
        "Apdex score", "Configurable Apdex threshold", "Five-minute latency buckets",
        "Five-minute request-volume buckets", "Five-minute error buckets",
        "Custom context-manager timers", "Synchronous function measurement",
        "Asynchronous function measurement", "Custom span averages",
        "Custom span maximum duration", "Custom span failure counts",
    ],
    "Project environment": [
        "Python version", "Python implementation", "Django version",
        "DEBUG state", "Settings module name", "Active timezone",
        "Default language", "USE_TZ state", "Root URL configuration",
        "Installed application inventory", "Middleware inventory",
        "Database alias inventory", "Database backend inventory",
        "Cache alias inventory", "Cache backend inventory",
        "Template backend inventory", "Email backend identification",
        "Default storage backend identification", "Static-files configuration",
        "Media URL configuration",
    ],
    "Diagnostics and health": [
        "DjangoPulse app registration check", "Middleware registration check",
        "SECRET_KEY presence check", "DEBUG deployment warning",
        "ALLOWED_HOSTS presence check", "Wildcard host warning",
        "SecurityMiddleware check", "SessionMiddleware check",
        "CSRF middleware check", "Authentication middleware check",
        "Database configuration check", "Optional database connectivity probe",
        "Cache configuration check", "Optional cache read/write probe",
        "Email backend configuration check", "Static-files app check",
        "ROOT_URLCONF check", "Active timezone check",
    ],
    "Developer tools": [
        "pulse management command", "JSON diagnostics output",
        "Optional dependency connectivity probes", "URL route inventory",
        "CSV request export", "JSON metrics API", "JSON health API",
        "JSON environment API", "Route naming decorator", "View exclusion decorator",
        "Custom timing context manager", "Sync and async measurement decorator",
        "Bounded in-memory event store", "Configurable sampling rate",
        "Configurable path exclusions", "Configurable slow-request threshold",
        "Configurable Apdex threshold", "Response correlation header",
    ],
    "Dashboard and operations": [
        "Live dashboard", "Automatic dashboard refresh", "Manual dashboard refresh",
        "Recent request table", "Slow endpoint ranking", "Latency trend chart",
        "HTTP status breakdown", "Method breakdown", "Endpoint search filter",
        "Error-only request filter", "Slow-only request filter",
        "CSV download action", "Responsive dark interface",
    ],
    "Privacy and safety": [
        "No request body persistence", "No query-string persistence",
        "No cookie persistence", "No raw header persistence",
        "No client IP persistence", "No user ID persistence",
        "No raw SQL persistence", "No bound SQL parameter persistence",
        "Only hashed normalized query shapes", "Exception class without exception message",
        "Staff-or-DEBUG dashboard access", "Bounded per-process memory",
    ],
}

FEATURES = tuple(
    {"category": category, "name": name}
    for category, names in FEATURE_GROUPS.items()
    for name in names
)

FEATURE_COUNT = len(FEATURES)

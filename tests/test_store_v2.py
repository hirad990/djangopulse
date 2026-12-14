from djangopulse.store import PulseEvent, PulseStore


def make_event(duration: float, *, status: int = 200, method: str = "GET") -> PulseEvent:
    return PulseEvent.create(
        request_id="trace-123",
        method=method,
        route="orders/<int:pk>/",
        status_code=status,
        duration_ms=duration,
        query_count=3,
        query_time_ms=4.5,
        slow=duration > 100,
        exception=status >= 500,
        exception_type="RuntimeError" if status >= 500 else "",
        view_name="orders.detail",
        is_ajax=True,
        is_secure=True,
        response_bytes=2048,
        content_type="application/json",
        duplicate_queries=2,
        db_alias_counts={"default": 2, "replica": 1},
        query_fingerprints=("abc123", "def456"),
    )


def test_snapshot_includes_extended_analytics():
    store = PulseStore(max_events=10)
    store.record(make_event(10))
    store.record(make_event(200, status=503, method="POST"))
    result = store.snapshot(apdex_t_ms=100)
    summary = result["summary"]

    assert summary["requests"] == 2
    assert summary["p95_duration_ms"] == 200
    assert summary["error_rate"] == 50
    assert summary["slow_requests"] == 1
    assert summary["duplicate_queries"] == 4
    assert summary["response_bytes"] == 4096
    assert summary["ajax_requests"] == 2
    assert summary["secure_requests"] == 2
    assert summary["route_count"] == 1
    assert summary["apdex"] == 0.75
    assert result["requests_by_method"] == {"GET": 1, "POST": 1}
    assert result["requests_by_status_family"] == {"2xx": 1, "5xx": 1}
    assert result["database"]["by_alias"] == {"default": 4, "replica": 2}
    assert result["views_by_name"] == {"orders.detail": 2}
    assert result["endpoints"][0]["query_time_ms"] == 9.0
    assert result["endpoint_rankings"]["by_requests"][0]["route"] == "orders/<int:pk>/"


def test_custom_spans_are_bounded_and_aggregated():
    store = PulseStore(max_spans=2)
    store.record_span("task.sync", 10)
    store.record_span("task.sync", 30, failed=True)
    store.record_span("task.other", 50)
    result = store.snapshot()
    assert len(result["custom_metrics"]) == 2
    sync = next(item for item in result["custom_metrics"] if item["name"] == "task.sync")
    assert sync["count"] == 1
    assert sync["failures"] == 1
    assert sync["avg_duration_ms"] == 30

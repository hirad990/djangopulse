from djangopulse.store import PulseEvent, PulseStore


def make_event(duration: float, *, status: int = 200, route: str = "items/<int:pk>/") -> PulseEvent:
    return PulseEvent.create(
        request_id="test-id",
        method="GET",
        route=route,
        status_code=status,
        duration_ms=duration,
        query_count=2,
        query_time_ms=1.5,
        slow=duration >= 100,
        exception=False,
    )


def test_store_is_bounded_and_keeps_newest_events():
    store = PulseStore(max_events=2)
    store.record(make_event(10))
    store.record(make_event(20))
    store.record(make_event(30))
    assert [event.duration_ms for event in store.events()] == [20, 30]
    assert store.snapshot()["summary"]["requests"] == 2


def test_snapshot_calculates_latency_and_error_metrics():
    store = PulseStore()
    store.record(make_event(10))
    store.record(make_event(20, status=503))
    store.record(make_event(30, route="health/"))
    summary = store.snapshot()["summary"]
    assert summary["requests"] == 3
    assert summary["avg_duration_ms"] == 20
    assert summary["p50_duration_ms"] == 20
    assert summary["p95_duration_ms"] == 30
    assert summary["errors"] == 1
    assert summary["slow_requests"] == 0
    assert summary["queries"] == 6
    assert len(store.snapshot()["endpoints"]) == 2


def test_reset_clears_the_store():
    store = PulseStore()
    store.record(make_event(10))
    store.reset()
    assert store.events() == []

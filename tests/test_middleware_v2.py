import pytest
from django.db import connection
from django.test import RequestFactory

from djangopulse.middleware import PulseMiddleware
from djangopulse.store import store


@pytest.mark.django_db
def test_duplicate_query_shapes_are_counted_without_storing_sql_or_values():
    def view(request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT ?", [111])
            cursor.execute("SELECT ?", [222])
        from django.http import HttpResponse
        return HttpResponse("ok")

    PulseMiddleware(view)(RequestFactory().get("/query-test/"))
    event = store.events()[-1]
    assert event.query_count == 2
    assert event.duplicate_queries == 1
    assert event.query_fingerprints
    assert "SELECT" not in str(event.query_fingerprints)
    assert "111" not in str(event.query_fingerprints)
    assert "222" not in str(event.query_fingerprints)


def test_unresolved_paths_are_not_persisted_as_route_names():
    from django.http import HttpResponse

    PulseMiddleware(lambda request: HttpResponse("ok"))(
        RequestFactory().get("/private-account-number-123456/")
    )
    assert store.events()[-1].route == "unresolved"
    assert "123456" not in store.events()[-1].route

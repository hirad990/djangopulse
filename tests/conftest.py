import pytest

from djangopulse.store import store


@pytest.fixture(autouse=True)
def clear_pulse_store():
    store.reset()
    yield
    store.reset()

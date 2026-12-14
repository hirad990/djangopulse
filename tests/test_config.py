import pytest
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings

from djangopulse.conf import get_config


def test_default_config_is_safe_and_enabled():
    with override_settings(DJANGOPULSE={}):
        config = get_config()
    assert config.enabled is True
    assert config.sample_rate == 1.0
    assert config.max_events == 2000
    assert config.excluded_path_prefixes == ("/__pulse__/",)
    assert config.track_queries is True


def test_config_parses_user_options():
    with override_settings(
        DJANGOPULSE={
            "ENABLED": False,
            "SAMPLE_RATE": 0.25,
            "SLOW_REQUEST_MS": 250,
            "MAX_EVENTS": 25,
            "EXCLUDED_PATH_PREFIXES": ["/health/"],
            "TRACK_QUERIES": False,
        }
    ):
        config = get_config()
    assert config.enabled is False
    assert config.sample_rate == 0.25
    assert config.slow_request_ms == 250
    assert config.max_events == 25
    assert config.excluded_path_prefixes == ("/__pulse__/", "/health/")
    assert config.track_queries is False


@pytest.mark.parametrize("value", [-0.1, 1.1, "not-a-number"])
def test_invalid_sample_rate_raises(value):
    with override_settings(DJANGOPULSE={"SAMPLE_RATE": value}):
        with pytest.raises(ImproperlyConfigured):
            get_config()


def test_invalid_excluded_prefixes_raise():
    with override_settings(DJANGOPULSE={"EXCLUDED_PATH_PREFIXES": "/health/"}):
        with pytest.raises(ImproperlyConfigured):
            get_config()

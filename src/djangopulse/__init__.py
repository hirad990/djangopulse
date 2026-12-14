"""DjangoPulse: a lightweight, privacy-first toolkit for Django developers."""

__version__ = "0.2.0"

from .decorators import measure, pulse_ignore, pulse_name, timer

__all__ = ["__version__", "measure", "pulse_ignore", "pulse_name", "timer"]


def get_version() -> str:
    """Return the installed DjangoPulse version."""
    return __version__

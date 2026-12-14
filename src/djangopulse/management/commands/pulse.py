import json

from django.conf import settings
from django.core.management.base import BaseCommand

from djangopulse import __version__
from djangopulse.conf import get_config
from djangopulse.store import store


class Command(BaseCommand):
    help = "Check DjangoPulse installation and show current-process metrics."

    def add_arguments(self, parser):
        parser.add_argument("--json", action="store_true", dest="as_json", help="Print diagnostics as JSON.")

    def handle(self, *args, **options):
        config = get_config()
        installed_apps = getattr(settings, "INSTALLED_APPS", ())
        middleware = getattr(settings, "MIDDLEWARE", ())
        app_ready = any(item == "djangopulse" or item.startswith("djangopulse.") for item in installed_apps)
        middleware_ready = "djangopulse.middleware.PulseMiddleware" in middleware
        result = {
            "version": __version__,
            "enabled": config.enabled,
            "app_installed": app_ready,
            "middleware_installed": middleware_ready,
            "debug": bool(settings.DEBUG),
            "current_process_metrics": store.snapshot()["summary"],
        }

        if options["as_json"]:
            self.stdout.write(json.dumps(result, indent=2))
            return

        self.stdout.write(self.style.SUCCESS(f"DjangoPulse {__version__}"))
        self.stdout.write(f"Collection enabled: {'yes' if config.enabled else 'no'}")
        self.stdout.write(f"App in INSTALLED_APPS: {'yes' if app_ready else 'no'}")
        self.stdout.write(f"Middleware configured: {'yes' if middleware_ready else 'no'}")
        self.stdout.write(f"DEBUG: {settings.DEBUG}")
        if not app_ready or not middleware_ready:
            self.stdout.write(self.style.WARNING("Complete the setup steps in the DjangoPulse README."))
        self.stdout.write(
            self.style.WARNING(
                "Live metrics are process-local. Open /__pulse__/ in the running server; "
                "a separate management command cannot read another worker's memory."
            )
        )

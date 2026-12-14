import json

from django.conf import settings
from django.core.management.base import BaseCommand

from djangopulse import __version__
from djangopulse.conf import get_config
from djangopulse.diagnostics import collect_environment, collect_routes, run_diagnostics
from djangopulse.store import store


class Command(BaseCommand):
    help = "Inspect DjangoPulse setup, project health, URL routes, and local metrics."

    def add_arguments(self, parser):
        parser.add_argument("--json", action="store_true", dest="as_json",
                            help="Print the report as JSON.")
        parser.add_argument("--doctor", action="store_true",
                            help="Run the DjangoPulse configuration and security checks.")
        parser.add_argument("--probe", action="store_true",
                            help="Also test configured database and cache connections.")
        parser.add_argument("--routes", action="store_true",
                            help="List URL patterns registered in the current project.")

    def handle(self, *args, **options):
        config = get_config()
        report = {
            "version": __version__,
            "enabled": config.enabled,
            "debug": bool(settings.DEBUG),
            "settings": {
                "sample_rate": config.sample_rate,
                "slow_request_ms": config.slow_request_ms,
                "max_events": config.max_events,
                "track_queries": config.track_queries,
                "apdex_t_ms": config.apdex_t_ms,
                "excluded_path_prefixes": list(config.excluded_path_prefixes),
            },
            "metrics": store.snapshot(apdex_t_ms=config.apdex_t_ms)["summary"],
            "diagnostics": run_diagnostics(probe=options["probe"]),
            "environment": collect_environment(),
        }
        if options["routes"]:
            report["routes"] = collect_routes()

        if options["as_json"]:
            self.stdout.write(json.dumps(report, indent=2, ensure_ascii=False))
            return

        self.stdout.write(self.style.SUCCESS(f"DjangoPulse {__version__}"))
        self.stdout.write(f"Collection enabled: {'yes' if config.enabled else 'no'}")
        self.stdout.write(f"DEBUG: {settings.DEBUG}")
        self.stdout.write(
            f"Sampling: {config.sample_rate:.0%} | "
            f"Slow threshold: {config.slow_request_ms:g} ms | "
            f"Memory window: {config.max_events}"
        )
        self.stdout.write(
            self.style.WARNING(
                "Metrics are process-local. A management command cannot read another "
                "server worker's memory; use the live dashboard for request metrics."
            )
        )

        if options["doctor"] or options["probe"]:
            diagnostics = report["diagnostics"]
            self.stdout.write("")
            self.stdout.write("DjangoPulse doctor")
            for check in diagnostics["checks"]:
                status = check["status"].upper()
                line = f"[{status}] {check['code']}: {check['message']}"
                if check["status"] == "error":
                    self.stdout.write(self.style.ERROR(line))
                elif check["status"] == "warning":
                    self.stdout.write(self.style.WARNING(line))
                else:
                    self.stdout.write(line)
            self.stdout.write(
                f"Result: {diagnostics['status']} "
                f"(errors={diagnostics['counts']['error']}, "
                f"warnings={diagnostics['counts']['warning']})"
            )

        if options["routes"]:
            self.stdout.write("")
            self.stdout.write("URL routes")
            for item in report["routes"]:
                self.stdout.write(
                    f"{item['route']}  [{item['name'] or 'unnamed'}]  {item['view']}"
                )

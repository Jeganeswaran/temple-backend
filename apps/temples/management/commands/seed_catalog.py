import json
from pathlib import Path

from django.core.management.base import BaseCommand

from apps.festivals.services import import_festivals
from apps.search.client import SEARCH_ERRORS
from apps.search.indexing import auto_sync_suspended, rebuild_index
from apps.temples.services.seed import import_catalog

DEFAULT_FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "catalog_seed.json"


class Command(BaseCommand):
    help = "Load (or refresh) deities, regions, temples, groups and festivals from a JSON export. Idempotent."

    def add_arguments(self, parser):
        parser.add_argument("--file", type=Path, default=DEFAULT_FIXTURE, help="Path to the catalogue JSON.")
        parser.add_argument("--skip-index", action="store_true", help="Do not rebuild the search index afterwards.")

    def handle(self, *args, file: Path, skip_index: bool, **options):
        data = json.loads(file.read_text(encoding="utf-8"))
        with auto_sync_suspended():  # one bulk rebuild instead of a sync per row
            counts = import_catalog(data)
            counts["festivals"] = import_festivals(data.get("festivals", []))
        summary = ", ".join(f"{count} {name.replace('_', ' ')}" for name, count in counts.items())
        self.stdout.write(self.style.SUCCESS(f"Catalogue loaded: {summary}."))

        if skip_index:
            return
        try:
            name, count = rebuild_index()
            self.stdout.write(self.style.SUCCESS(f"Search index rebuilt: {count} temple(s) in {name}."))
        except SEARCH_ERRORS as exc:
            self.stdout.write(
                self.style.WARNING(
                    f"Search index not rebuilt (Elasticsearch unavailable: {exc}). "
                    "Run `manage.py search_index rebuild` once it is up."
                )
            )

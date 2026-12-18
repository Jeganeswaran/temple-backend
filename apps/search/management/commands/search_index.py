import sys

from django.core.management.base import BaseCommand, CommandError

from apps.search.client import SEARCH_ERRORS
from apps.search.indexing import ensure_index, index_status, rebuild_index


class Command(BaseCommand):
    help = "Manage the Elasticsearch temple index."

    def add_arguments(self, parser):
        parser.add_argument(
            "action",
            choices=["rebuild", "ensure", "status"],
            help="rebuild: reindex everything into a new index and swap the alias (zero downtime); "
            "ensure: create the index if missing; status: show the live index.",
        )
        parser.add_argument(
            "--yes",
            "--noinput",
            "--no-input",
            action="store_true",
            dest="assume_yes",
            help="If the target index already exists, delete and recreate it without prompting.",
        )

    def _confirm_replace(self, name: str) -> bool:
        if self.assume_yes:
            self.stdout.write(self.style.WARNING(f"Index {name} already exists; deleting and recreating it."))
            return True
        if not self.interactive:
            return False
        answer = input(f"Index '{name}' already exists. Delete it and create it again? [y/N]: ")
        return answer.strip().lower() in {"y", "yes"}

    def handle(self, *args, action: str, assume_yes: bool, **options):
        self.assume_yes = assume_yes
        self.interactive = sys.stdin.isatty()
        try:
            if action == "rebuild":
                name, count = rebuild_index(on_conflict=self._confirm_replace)
                self.stdout.write(self.style.SUCCESS(f"Indexed {count} temple(s) into {name}."))
            elif action == "ensure":
                alias = ensure_index(on_conflict=self._confirm_replace)
                self.stdout.write(self.style.SUCCESS(f"Index ready behind alias {alias}."))
            else:
                self.stdout.write(str(index_status()))
        except SEARCH_ERRORS as exc:
            hint = " Re-run with --yes to delete and recreate it." if "resource_already_exists" in str(exc) else ""
            raise CommandError(f"Elasticsearch error: {exc}.{hint}") from exc

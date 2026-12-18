from django.apps import AppConfig


class SearchConfig(AppConfig):
    name = "apps.search"
    label = "search"
    verbose_name = "Search (Elasticsearch)"

    def ready(self):
        from . import signals  # noqa: F401  (connect index-sync receivers)

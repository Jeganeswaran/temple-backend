import logging

from django.tasks import task

from .client import SEARCH_ERRORS
from .indexing import sync_temples

logger = logging.getLogger(__name__)


@task
def sync_temples_task(temple_ids: list[str]) -> None:
    try:
        result = sync_temples(temple_ids)
        logger.debug("Search sync: %s", result)
    except SEARCH_ERRORS:
        # The database write already succeeded; a later sync or rebuild repairs the index.
        logger.exception("Search sync failed for %d temple(s); run `manage.py search_index rebuild`", len(temple_ids))

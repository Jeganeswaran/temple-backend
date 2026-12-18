"""
Write side of the search index. The database is the source of truth; the index can always be
rebuilt from it. Rebuilds go into a fresh versioned index and swap the alias atomically, so
readers never see a half-built index.
"""

import logging
import threading
from collections.abc import Callable, Iterable
from contextlib import contextmanager, suppress

from django.utils import timezone
from elasticsearch import BadRequestError, NotFoundError, helpers

from apps.temples.selectors.temples import temple_queryset

from .client import get_client, temples_alias
from .documents import MAPPINGS, index_settings, temple_document

logger = logging.getLogger(__name__)
_state = threading.local()

# Called with the index name when it already exists; return True to delete and recreate it.
ConflictHandler = Callable[[str], bool]

# Creating/deleting an index waits for shard allocation, which can far exceed the search timeout.
# A client-side timeout here is dangerous: the server still creates the index and the retry fails.
INDEX_ADMIN_TIMEOUT = 30.0


@contextmanager
def auto_sync_suspended():
    """Skip signal-driven syncing (e.g. during bulk imports that end with a rebuild)."""
    previous = getattr(_state, "suspended", False)
    _state.suspended = True
    try:
        yield
    finally:
        _state.suspended = previous


def auto_sync_is_suspended() -> bool:
    return getattr(_state, "suspended", False)


def _indexable_temples():
    return temple_queryset().prefetch_related("groups")


def _is_already_exists(exc: BadRequestError) -> bool:
    return exc.message == "resource_already_exists_exception"


def _create_index(name: str, on_conflict: ConflictHandler | None = None) -> None:
    """
    Create ``name``. If it already exists (e.g. a create that timed out client-side but succeeded
    server-side, then got retried), ask ``on_conflict`` whether to delete and recreate it.
    """
    client = get_client().options(request_timeout=INDEX_ADMIN_TIMEOUT)
    try:
        client.indices.create(index=name, settings=index_settings(), mappings=MAPPINGS)
    except BadRequestError as exc:
        if not (_is_already_exists(exc) and on_conflict and on_conflict(name)):
            raise
        logger.warning("Search index %s already exists; deleting and recreating it", name)
        client.indices.delete(index=name)
        client.indices.create(index=name, settings=index_settings(), mappings=MAPPINGS)


def _new_index_name() -> str:
    return f"{temples_alias()}_{timezone.now():%Y%m%d%H%M%S%f}"


def ensure_index(on_conflict: ConflictHandler | None = None) -> str:
    """Create the first versioned index and alias if none exists. Returns the alias."""
    client, alias = get_client(), temples_alias()
    if not client.indices.exists_alias(name=alias):
        name = _new_index_name()
        _create_index(name, on_conflict)
        client.indices.put_alias(index=name, name=alias)
        logger.info("Created search index %s (alias %s)", name, alias)
    return alias


def _actions(index: str, temples) -> Iterable[dict]:
    for temple in temples:
        yield {"_op_type": "index", "_index": index, "_id": str(temple.pk), "_source": temple_document(temple)}


def sync_temples(temple_ids: Iterable) -> dict[str, int]:
    """Index the given temples; remove those that are unpublished or deleted."""
    ids = {str(i) for i in temple_ids}
    if not ids:
        return {"indexed": 0, "removed": 0}
    alias = ensure_index()
    temples = list(_indexable_temples().filter(pk__in=ids))
    indexed, _ = helpers.bulk(get_client(), _actions(alias, temples))
    removed = ids - {str(t.pk) for t in temples}
    for temple_id in removed:
        with suppress(NotFoundError):
            get_client().delete(index=alias, id=temple_id)
    return {"indexed": indexed, "removed": len(removed)}


def rebuild_index(on_conflict: ConflictHandler | None = None) -> tuple[str, int]:
    """Build a fresh index from the database and atomically point the alias at it."""
    client, alias = get_client(), temples_alias()
    name = _new_index_name()
    _create_index(name, on_conflict)
    count, _ = helpers.bulk(client, _actions(name, _indexable_temples().iterator(chunk_size=500)))
    client.indices.refresh(index=name)

    previous = list(client.indices.get_alias(name=alias)) if client.indices.exists_alias(name=alias) else []
    actions = [{"remove": {"index": old, "alias": alias}} for old in previous] + [{"add": {"index": name, "alias": alias}}]
    client.indices.update_aliases(actions=actions)
    for old in previous:
        client.indices.delete(index=old)
    logger.info("Rebuilt search index %s with %d temples", name, count)
    return name, count


def index_status() -> dict:
    client, alias = get_client(), temples_alias()
    if not client.indices.exists_alias(name=alias):
        return {"alias": alias, "index": None, "documents": 0}
    index = next(iter(client.indices.get_alias(name=alias)))
    return {"alias": alias, "index": index, "documents": client.count(index=alias)["count"]}

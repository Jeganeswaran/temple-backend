"""Elasticsearch connection. One client per process (it is thread-safe and pools connections)."""

import logging
from functools import lru_cache

from django.conf import settings
from elastic_transport import TransportError
from elasticsearch import ApiError, Elasticsearch

logger = logging.getLogger(__name__)

# Anything that means "search is unavailable right now" — callers fall back or log.
SEARCH_ERRORS: tuple[type[Exception], ...] = (ApiError, TransportError)


@lru_cache(maxsize=1)
def get_client() -> Elasticsearch:
    config = settings.ELASTICSEARCH
    options: dict = {
        "hosts": [config["URL"]],
        "request_timeout": config["TIMEOUT"],
        "retry_on_timeout": True,
        "max_retries": 2,
    }
    if config["API_KEY"]:
        options["api_key"] = config["API_KEY"]
    elif config["USERNAME"]:
        options["basic_auth"] = (config["USERNAME"], config["PASSWORD"])
    if config["CA_CERTS"]:
        options["ca_certs"] = config["CA_CERTS"]
    return Elasticsearch(**options)


def temples_alias() -> str:
    """Readers and writers use this alias; it points at the current versioned index."""
    return f"{settings.ELASTICSEARCH['INDEX_PREFIX']}temples"


def ping() -> bool:
    try:
        return bool(get_client().options(request_timeout=1, max_retries=0).ping())
    except Exception:  # health checks must never raise
        return False

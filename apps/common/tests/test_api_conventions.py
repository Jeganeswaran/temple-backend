from unittest import mock

import pytest
from django.db import DatabaseError
from django.urls import reverse

from apps.common.exceptions import api_exception_handler

pytestmark = pytest.mark.django_db


def test_unknown_url_returns_json_404(api_client):
    response = api_client.get("/api/v1/does-not-exist/")
    assert response.status_code == 404
    assert response.json() == {"success": False, "message": "Not found.", "code": "not_found", "errors": {}}


def test_request_id_is_generated_and_echoed(api_client):
    generated = api_client.get(reverse("health-live"))
    assert len(generated["X-Request-ID"]) == 32
    echoed = api_client.get(reverse("health-live"), HTTP_X_REQUEST_ID="trace-123")
    assert echoed["X-Request-ID"] == "trace-123"
    sanitized = api_client.get(reverse("health-live"), HTTP_X_REQUEST_ID="bad id\nwith newline")
    assert sanitized["X-Request-ID"] != "bad id\nwith newline"


def test_success_envelope(api_client):
    assert api_client.get(reverse("health-live")).json() == {
        "success": True,
        "message": "Data retrieved successfully.",
        "data": {"status": "ok", "checks": {}},
        "meta": {},
    }


def test_health_reports_degraded_search(api_client):
    with mock.patch("apps.search.client.ping", return_value=False):
        response = api_client.get(reverse("health"))
    assert response.status_code == 200
    assert response.json()["data"] == {"status": "degraded", "checks": {"database": "ok", "search": "unavailable"}}


def test_health_ok(api_client):
    with mock.patch("apps.search.client.ping", return_value=True):
        assert api_client.get(reverse("health")).json()["data"]["status"] == "ok"


def test_unexpected_errors_are_hidden_and_logged(caplog):
    response = api_exception_handler(RuntimeError("secret internals"), {"view": None})
    assert response.status_code == 500
    assert "secret" not in str(response.data)
    assert "Unhandled error" in caplog.text


def test_database_errors_map_to_503():
    response = api_exception_handler(DatabaseError("connection lost"), {"view": None})
    assert response.status_code == 503 and response.data["code"] == "database_error"


def test_openapi_schema_generates(api_client):
    response = api_client.get(reverse("schema"), HTTP_ACCEPT="application/vnd.oai.openapi+json")
    assert response.status_code == 200
    schema = response.json()
    assert "/api/v1/search/temples/" in schema["paths"]
    ok = schema["paths"]["/api/v1/temples/{slug}/"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
    assert set(ok["properties"]) == {"success", "message", "data", "meta"}

import logging

from django.db import connection
from django.http import JsonResponse
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .exceptions import error_body

logger = logging.getLogger(__name__)

_health_schema = inline_serializer(
    "Health", {"status": serializers.CharField(), "checks": serializers.DictField(child=serializers.CharField())}
)


class LivenessView(APIView):
    """The process is up. Cheap; for container liveness probes."""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes: list = []

    @extend_schema(tags=["health"], summary="Liveness probe", responses={200: _health_schema})
    def get(self, request):
        return Response({"status": "ok", "checks": {}})


class HealthView(APIView):
    """Readiness: database must be reachable. Search is reported but optional (DB fallback exists)."""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes: list = []

    @extend_schema(
        tags=["health"], summary="Readiness probe (database + search)", responses={200: _health_schema, 503: _health_schema}
    )
    def get(self, request):
        from apps.search.client import ping as search_ping  # optional dependency; imported lazily

        checks = {"database": "ok", "search": "ok" if search_ping() else "unavailable"}
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Exception:
            logger.exception("Health check: database unreachable")
            checks["database"] = "unavailable"
        healthy = checks["database"] == "ok"
        overall = "ok" if healthy and checks["search"] == "ok" else ("degraded" if healthy else "unavailable")
        return Response(
            {"status": overall, "checks": checks},
            status=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        )


def json_not_found(request, exception=None):
    return JsonResponse(error_body("Not found.", "not_found"), status=404)


def json_server_error(request):
    return JsonResponse(error_body("An unexpected error occurred.", "server_error"), status=500)

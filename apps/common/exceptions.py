"""
Centralized API error handling. Every error response has the shape
{"success": false, "message": str, "code": str, "errors": {...}} and never leaks
stack traces or internal details.
"""

import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import DatabaseError, IntegrityError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.serializers import as_serializer_error
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


class BusinessError(exceptions.APIException):
    """An expected domain rule violation raised by the service layer."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "The request could not be completed."
    default_code = "business_error"

    def __init__(self, detail: str | None = None, code: str | None = None, status_code: int | None = None):
        super().__init__(detail, code)
        if status_code is not None:
            self.status_code = status_code


class ConflictError(BusinessError):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "The resource is in a state that does not allow this operation."
    default_code = "conflict"


def error_body(message: str, code: str, errors: dict | list | None = None) -> dict:
    return {"success": False, "message": message, "code": code, "errors": errors or {}}


def _first_message(detail) -> str:
    if isinstance(detail, dict):
        if "detail" in detail:
            return _first_message(detail["detail"])
        return _first_message(next(iter(detail.values()), ""))
    if isinstance(detail, list):
        return _first_message(detail[0]) if detail else ""
    return str(detail)


def _translate_django_exception(exc: Exception) -> Exception:
    if isinstance(exc, DjangoValidationError):
        return exceptions.ValidationError(as_serializer_error(exc))
    if isinstance(exc, Http404):
        return exceptions.NotFound()
    if isinstance(exc, DjangoPermissionDenied):
        return exceptions.PermissionDenied()
    return exc


def api_exception_handler(exc: Exception, context: dict) -> Response | None:
    exc = _translate_django_exception(exc)
    response = drf_exception_handler(exc, context)

    if response is not None:
        detail = exc.detail if isinstance(exc, exceptions.APIException) else response.data
        code = exc.get_codes() if isinstance(exc, exceptions.APIException) else "error"
        if isinstance(exc, exceptions.ValidationError):
            errors = detail if isinstance(detail, dict) else {"non_field_errors": detail}
            response.data = error_body("Validation failed.", "validation_error", errors)
        else:
            if isinstance(code, dict):  # e.g. simplejwt's {"detail": ..., "code": ..., "messages": [...]}
                code = code.get("code") or code.get("detail") or "error"
            response.data = error_body(_first_message(detail), str(code))
        return response

    view = context.get("view").__class__.__name__ if context.get("view") else "unknown"
    if isinstance(exc, IntegrityError):
        logger.warning("Integrity error in %s: %s", view, exc)
        return Response(
            error_body("The request conflicts with existing data.", "integrity_error"),
            status=status.HTTP_409_CONFLICT,
        )
    if isinstance(exc, DatabaseError):
        logger.exception("Database error in %s", view)
        return Response(
            error_body("A temporary server error occurred. Please retry.", "database_error"),
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    logger.exception("Unhandled error in %s", view)
    return Response(error_body("An unexpected error occurred.", "server_error"), status=500)

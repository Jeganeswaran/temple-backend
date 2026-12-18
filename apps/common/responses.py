from rest_framework import status as http_status
from rest_framework.response import Response


def success_response(
    data=None, message: str | None = None, status: int = http_status.HTTP_200_OK, meta: dict | None = None
) -> Response:
    """Return a response with a custom success message and/or meta (the renderer adds the envelope)."""
    response = Response(data, status=status)
    response.message = message
    response.meta = meta
    return response

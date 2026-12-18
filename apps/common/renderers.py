"""
Wraps successful JSON responses in the standard envelope:
{"success": true, "message": str, "data": ..., "meta": {...}}

Views keep returning plain serializer data; errors are already enveloped by the
exception handler and paginated responses by the paginator, so both pass through.
"""

from rest_framework.renderers import JSONRenderer

DEFAULT_MESSAGES = {
    "GET": "Data retrieved successfully.",
    "POST": "Created successfully.",
    "PUT": "Updated successfully.",
    "PATCH": "Updated successfully.",
    "DELETE": "Deleted successfully.",
}


def is_enveloped(data) -> bool:
    return isinstance(data, dict) and isinstance(data.get("success"), bool) and "message" in data


class EnvelopeJSONRenderer(JSONRenderer):
    charset = "utf-8"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        renderer_context = renderer_context or {}
        response = renderer_context.get("response")
        request = renderer_context.get("request")

        if response is None or response.status_code == 204 or response.status_code >= 400 or is_enveloped(data):
            return super().render(data, accepted_media_type, renderer_context)

        method = getattr(request, "method", "GET")
        if method == "POST" and response.status_code == 200:
            default_message = "Request processed successfully."
        else:
            default_message = DEFAULT_MESSAGES.get(method, "Request processed successfully.")
        envelope = {
            "success": True,
            "message": getattr(response, "message", None) or default_message,
            "data": data,
            "meta": getattr(response, "meta", None) or {},
        }
        return super().render(envelope, accepted_media_type, renderer_context)

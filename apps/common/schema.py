"""drf-spectacular post-processing: document the success envelope added by EnvelopeJSONRenderer."""


def _is_envelope(schema: dict) -> bool:
    return "success" in schema.get("properties", {})


def wrap_success_responses(result, generator, request, public):
    for path_item in result.get("paths", {}).values():
        for operation in path_item.values():
            if not isinstance(operation, dict):
                continue
            for status_code, response in operation.get("responses", {}).items():
                if not str(status_code).startswith("2") or str(status_code) == "204":
                    continue
                media = response.get("content", {}).get("application/json")
                if not media or _is_envelope(media.get("schema", {})):
                    continue
                media["schema"] = {
                    "type": "object",
                    "required": ["success", "message", "data", "meta"],
                    "properties": {
                        "success": {"type": "boolean", "example": True},
                        "message": {"type": "string"},
                        "data": media.get("schema", {}),
                        "meta": {"type": "object"},
                    },
                }
    return result

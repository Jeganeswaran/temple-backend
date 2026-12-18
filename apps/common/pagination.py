import math

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


def pagination_meta(*, page: int, page_size: int, total: int) -> dict:
    return {
        "page": page,
        "page_size": page_size,
        "total_items": total,
        "total_pages": math.ceil(total / page_size) if page_size else 0,
    }


PAGINATION_META_SCHEMA = {
    "type": "object",
    "properties": {
        "page": {"type": "integer", "example": 1},
        "page_size": {"type": "integer", "example": 20},
        "total_items": {"type": "integer", "example": 42},
        "total_pages": {"type": "integer", "example": 3},
        "next": {"type": "string", "format": "uri", "nullable": True},
        "previous": {"type": "string", "format": "uri", "nullable": True},
    },
}


class StandardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data):
        meta = pagination_meta(page=self.page.number, page_size=self.page.paginator.per_page, total=self.page.paginator.count)
        meta.update(next=self.get_next_link(), previous=self.get_previous_link())
        return Response({"success": True, "message": "Data retrieved successfully.", "data": data, "meta": {"pagination": meta}})

    def get_paginated_response_schema(self, schema):
        return {
            "type": "object",
            "required": ["success", "message", "data", "meta"],
            "properties": {
                "success": {"type": "boolean", "example": True},
                "message": {"type": "string"},
                "data": schema,
                "meta": {"type": "object", "properties": {"pagination": PAGINATION_META_SCHEMA}},
            },
        }

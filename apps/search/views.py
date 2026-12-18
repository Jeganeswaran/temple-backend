from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.common.pagination import pagination_meta
from apps.common.responses import success_response
from apps.common.serializers import ErrorResponseSerializer
from apps.temples.serializers.temple import TempleListSerializer

from .queries import TempleSearchParams
from .serializers import SuggestionSerializer, SuggestQuerySerializer, TempleSearchQuerySerializer
from .services import search_temples, suggest_temples


class PublicSearchView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "search"


@extend_schema(tags=["search"])
class TempleSearchView(PublicSearchView):
    @extend_schema(
        summary="Search temples",
        description=(
            "Full-text, typo-tolerant, multilingual search powered by Elasticsearch, with optional "
            "filters and geo radius. `meta.backend` is `database` when search fell back to the "
            "database because Elasticsearch was unavailable."
        ),
        parameters=[TempleSearchQuerySerializer],
        responses={200: TempleListSerializer(many=True), 400: ErrorResponseSerializer, 429: ErrorResponseSerializer},
    )
    def get(self, request):
        params = TempleSearchQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        search = TempleSearchParams(**params.validated_data)
        result = search_temples(search)
        return success_response(
            TempleListSerializer(result.temples, many=True).data,
            meta={
                "pagination": pagination_meta(page=search.page, page_size=search.page_size, total=result.total),
                "backend": result.backend,
                "sort": search.effective_sort,
            },
        )


@extend_schema(tags=["search"])
class SuggestView(PublicSearchView):
    @extend_schema(
        summary="Autocomplete temple names",
        parameters=[SuggestQuerySerializer],
        responses={200: SuggestionSerializer(many=True), 400: ErrorResponseSerializer},
    )
    def get(self, request):
        params = SuggestQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        suggestions, backend = suggest_temples(params.validated_data["q"].strip(), params.validated_data["limit"])
        return success_response(suggestions, meta={"backend": backend})

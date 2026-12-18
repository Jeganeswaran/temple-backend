from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.common.permissions import IsModeratorOrReadOnly, is_moderator
from apps.common.serializers import ErrorResponseSerializer

from ..filters import TempleFilter
from ..selectors import temples as selectors
from ..serializers.temple import TempleDetailSerializer, TempleListSerializer, TempleWriteSerializer
from ..services import temples as services


class NearbyQuerySerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)
    limit = serializers.IntegerField(min_value=1, max_value=50, default=6)
    radius_km = serializers.FloatField(min_value=1, max_value=5000, required=False)


class NearbyOfTempleQuerySerializer(serializers.Serializer):
    limit = serializers.IntegerField(min_value=1, max_value=50, default=6)


WRITE_ERRORS = {400: ErrorResponseSerializer, 401: ErrorResponseSerializer, 403: ErrorResponseSerializer}


@extend_schema_view(
    list=extend_schema(summary="List temples", description="Public. Moderators also see unpublished temples."),
    retrieve=extend_schema(summary="Get a temple by slug", responses={200: TempleDetailSerializer, 404: ErrorResponseSerializer}),
    create=extend_schema(
        summary="Create a temple (moderators)",
        request=TempleWriteSerializer,
        responses={201: TempleDetailSerializer, **WRITE_ERRORS},
    ),
    update=extend_schema(
        summary="Replace a temple (moderators)",
        request=TempleWriteSerializer,
        responses={200: TempleDetailSerializer, **WRITE_ERRORS},
    ),
    partial_update=extend_schema(
        summary="Update a temple (moderators)",
        request=TempleWriteSerializer,
        responses={200: TempleDetailSerializer, **WRITE_ERRORS},
    ),
    destroy=extend_schema(summary="Delete a temple (moderators)", responses={204: None, **WRITE_ERRORS}),
)
@extend_schema(tags=["temples"])
class TempleViewSet(ModelViewSet):
    lookup_field = "slug"
    lookup_value_regex = r"[-a-zA-Z0-9_]+"
    permission_classes = [IsModeratorOrReadOnly]
    filterset_class = TempleFilter
    ordering_fields = ["sort_order", "slug", "created_at", "name__en"]
    ordering = ["sort_order", "slug"]

    def get_queryset(self):
        include_unpublished = is_moderator(self.request.user)
        if self.action == "list":
            return selectors.temple_queryset(include_unpublished=include_unpublished)
        return selectors.temple_detail_queryset(include_unpublished=include_unpublished)

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return TempleWriteSerializer
        if self.action in ("list", "near", "nearby"):
            return TempleListSerializer
        return TempleDetailSerializer

    def _detail_response(self, temple, status_code=status.HTTP_200_OK):
        fresh = selectors.get_temple_by_slug(temple.slug, include_unpublished=True)
        return Response(TempleDetailSerializer(fresh, context=self.get_serializer_context()).data, status=status_code)

    def create(self, request, *args, **kwargs):
        serializer = TempleWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self._detail_response(services.create_temple(serializer.validated_data), status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        temple = self.get_object()
        serializer = TempleWriteSerializer(temple, data=request.data, partial=kwargs.get("partial", False))
        serializer.is_valid(raise_exception=True)
        return self._detail_response(services.update_temple(temple, serializer.validated_data))

    def perform_destroy(self, instance):
        services.delete_temple(instance)

    @extend_schema(
        summary="Temples nearest to a point",
        parameters=[NearbyQuerySerializer],
        responses={200: TempleListSerializer(many=True), 400: ErrorResponseSerializer},
    )
    @action(detail=False, methods=["get"], permission_classes=[AllowAny], pagination_class=None, filter_backends=[])
    def near(self, request):
        params = NearbyQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        p = params.validated_data
        temples = selectors.get_nearest_temples(lat=p["lat"], lng=p["lng"], limit=p["limit"], max_km=p.get("radius_km"))
        return Response(TempleListSerializer(temples, many=True).data)

    @extend_schema(
        summary="Temples nearest to this temple",
        parameters=[NearbyOfTempleQuerySerializer],
        responses={200: TempleListSerializer(many=True), 404: ErrorResponseSerializer},
    )
    @action(detail=True, methods=["get"], permission_classes=[AllowAny], pagination_class=None, filter_backends=[])
    def nearby(self, request, slug=None):
        temple = self.get_object()
        params = NearbyOfTempleQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        temples = selectors.get_nearest_temples(
            lat=float(temple.latitude), lng=float(temple.longitude), limit=params.validated_data["limit"], exclude_id=temple.pk
        )
        return Response(TempleListSerializer(temples, many=True).data)

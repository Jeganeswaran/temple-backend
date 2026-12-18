from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.common.permissions import IsModeratorOrReadOnly

from . import services
from .filters import FestivalFilter
from .selectors import festival_calendar, get_next_festival
from .serializers import FestivalSerializer


@extend_schema_view(
    list=extend_schema(summary="Festival calendar", description="Upcoming festivals first (soonest first), then past ones."),
    retrieve=extend_schema(summary="Get a festival"),
    create=extend_schema(summary="Create a festival (moderators)"),
    update=extend_schema(summary="Replace a festival (moderators)"),
    partial_update=extend_schema(summary="Update a festival (moderators)"),
    destroy=extend_schema(summary="Delete a festival (moderators)"),
)
@extend_schema(tags=["festivals"])
class FestivalViewSet(ModelViewSet):
    serializer_class = FestivalSerializer
    permission_classes = [IsModeratorOrReadOnly]
    filterset_class = FestivalFilter
    ordering_fields: list = []  # calendar ordering is fixed

    def get_queryset(self):
        return festival_calendar()

    def _respond(self, festival, status_code):
        annotated = self.get_queryset().get(pk=festival.pk)  # re-read with the `is_past` annotation
        return Response(self.get_serializer(annotated).data, status=status_code)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self._respond(services.create_festival(serializer.validated_data), status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        serializer = self.get_serializer(self.get_object(), data=request.data, partial=kwargs.get("partial", False))
        serializer.is_valid(raise_exception=True)
        return self._respond(services.update_festival(serializer.instance, serializer.validated_data), status.HTTP_200_OK)

    @extend_schema(
        summary="The next upcoming festival",
        description="`data` is null when none is scheduled.",
        responses={200: FestivalSerializer},
    )
    @action(detail=False, methods=["get"], permission_classes=[AllowAny], filter_backends=[], pagination_class=None)
    def next(self, request):
        festival = get_next_festival()
        return Response(self.get_serializer(festival).data if festival else None)

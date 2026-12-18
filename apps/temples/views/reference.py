from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework.permissions import AllowAny
from rest_framework.viewsets import ReadOnlyModelViewSet

from ..selectors import reference as selectors
from ..serializers.group import TempleGroupDetailSerializer, TempleGroupSerializer
from ..serializers.reference import ArchitectureStyleSerializer, DeitySerializer, RegionSerializer


class PublicReferenceViewSet(ReadOnlyModelViewSet):
    """Small lookup lists: public, unpaginated, addressed by `code`."""

    permission_classes = [AllowAny]
    pagination_class = None
    filter_backends: list = []
    lookup_field = "code"


@extend_schema_view(list=extend_schema(summary="List deities"), retrieve=extend_schema(summary="Get a deity"))
@extend_schema(tags=["catalogue"])
class DeityViewSet(PublicReferenceViewSet):
    serializer_class = DeitySerializer

    def get_queryset(self):
        return selectors.deities_with_counts()


@extend_schema_view(list=extend_schema(summary="List regions"), retrieve=extend_schema(summary="Get a region"))
@extend_schema(tags=["catalogue"])
class RegionViewSet(PublicReferenceViewSet):
    serializer_class = RegionSerializer

    def get_queryset(self):
        return selectors.regions_with_counts()


@extend_schema_view(
    list=extend_schema(summary="List architecture styles"), retrieve=extend_schema(summary="Get an architecture style")
)
@extend_schema(tags=["catalogue"])
class ArchitectureStyleViewSet(PublicReferenceViewSet):
    serializer_class = ArchitectureStyleSerializer

    def get_queryset(self):
        return selectors.architecture_styles_with_counts()


@extend_schema_view(
    list=extend_schema(summary="List temple groups and yatra circuits"),
    retrieve=extend_schema(summary="Get a temple group with its member temples"),
)
@extend_schema(tags=["catalogue"])
class TempleGroupViewSet(PublicReferenceViewSet):
    lookup_field = "slug"

    def get_queryset(self):
        return selectors.temple_group_detail() if self.action == "retrieve" else selectors.temple_groups()

    def get_serializer_class(self):
        return TempleGroupDetailSerializer if self.action == "retrieve" else TempleGroupSerializer

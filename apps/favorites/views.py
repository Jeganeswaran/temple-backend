from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.serializers import ErrorResponseSerializer

from .selectors import user_favorites
from .serializers import AddFavoriteSerializer, FavoriteSerializer
from .services import add_favorite, remove_favorite


@extend_schema(tags=["favorites"])
class FavoriteListView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = FavoriteSerializer
    filter_backends: list = []

    def get_queryset(self):
        return user_favorites(self.request.user)

    @extend_schema(
        summary="List my favourite temples", responses={200: FavoriteSerializer(many=True), 401: ErrorResponseSerializer}
    )
    def get(self, request):
        page = self.paginate_queryset(self.get_queryset())
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @extend_schema(
        summary="Add a temple to my favourites",
        description="Idempotent: returns 201 when added, 200 when it was already a favourite.",
        request=AddFavoriteSerializer,
        responses={200: FavoriteSerializer, 201: FavoriteSerializer, 404: ErrorResponseSerializer},
    )
    def post(self, request):
        payload = AddFavoriteSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        favorite, created = add_favorite(user=request.user, temple_slug=payload.validated_data["temple"])
        favorite = self.get_queryset().get(pk=favorite.pk)
        return Response(FavoriteSerializer(favorite).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


@extend_schema(tags=["favorites"])
class FavoriteDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Remove a temple from my favourites", responses={204: None, 401: ErrorResponseSerializer})
    def delete(self, request, temple_slug: str):
        remove_favorite(user=request.user, temple_slug=temple_slug)
        return Response(status=status.HTTP_204_NO_CONTENT)

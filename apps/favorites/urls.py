from django.urls import path

from .views import FavoriteDetailView, FavoriteListView

urlpatterns = [
    path("", FavoriteListView.as_view(), name="favorite-list"),
    path("<slug:temple_slug>/", FavoriteDetailView.as_view(), name="favorite-detail"),
]

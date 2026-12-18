from django.urls import path

from .views import SuggestView, TempleSearchView

urlpatterns = [
    path("temples/", TempleSearchView.as_view(), name="search-temples"),
    path("suggest/", SuggestView.as_view(), name="search-suggest"),
]

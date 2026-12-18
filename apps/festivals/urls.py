from rest_framework.routers import SimpleRouter

from .views import FestivalViewSet

router = SimpleRouter()
router.register("", FestivalViewSet, basename="festival")

urlpatterns = router.urls

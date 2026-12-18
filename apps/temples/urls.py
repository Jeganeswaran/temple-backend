from rest_framework.routers import DefaultRouter

from .views.reference import ArchitectureStyleViewSet, DeityViewSet, RegionViewSet, TempleGroupViewSet
from .views.temples import TempleViewSet

router = DefaultRouter()
router.include_root_view = False
router.register("deities", DeityViewSet, basename="deity")
router.register("regions", RegionViewSet, basename="region")
router.register("architecture-styles", ArchitectureStyleViewSet, basename="architecture-style")
router.register("temple-groups", TempleGroupViewSet, basename="temple-group")
router.register("temples", TempleViewSet, basename="temple")

urlpatterns = router.urls

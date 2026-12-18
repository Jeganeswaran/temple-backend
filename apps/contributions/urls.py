from rest_framework.routers import SimpleRouter

from .views import ContactMessageViewSet, SubmissionViewSet

router = SimpleRouter()
router.register("submissions", SubmissionViewSet, basename="submission")
router.register("contact-messages", ContactMessageViewSet, basename="contact-message")

urlpatterns = router.urls

import django_filters

from .models import ContactMessage, TempleSubmission


class SubmissionFilter(django_filters.FilterSet):
    class Meta:
        model = TempleSubmission
        fields = ["status"]


class ContactMessageFilter(django_filters.FilterSet):
    class Meta:
        model = ContactMessage
        fields = ["is_resolved", "subject"]

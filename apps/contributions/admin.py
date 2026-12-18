from django.contrib import admin, messages

from .models import ContactMessage, SubmissionPhoto, SubmissionStatus, TempleSubmission
from .services import review_submission, set_contact_message_resolved


class SubmissionPhotoInline(admin.TabularInline):
    model = SubmissionPhoto
    extra = 0
    readonly_fields = ["image", "width", "height", "content_type", "created_at"]
    can_delete = False


@admin.register(TempleSubmission)
class TempleSubmissionAdmin(admin.ModelAdmin):
    list_display = ["temple_name", "city", "state", "status", "submitter_email", "created_at"]
    list_filter = ["status", "deity", "region"]
    search_fields = ["temple_name", "city", "state", "submitter_email"]
    readonly_fields = ["status", "reviewed_by", "reviewed_at", "submitted_by", "created_at", "updated_at"]
    inlines = [SubmissionPhotoInline]
    actions = ["approve", "reject"]

    def _review(self, request, queryset, decision):
        reviewed = 0
        for submission in queryset.filter(status=SubmissionStatus.PENDING):
            review_submission(submission_id=submission.pk, reviewer=request.user, decision=decision)
            reviewed += 1
        self.message_user(request, f"{reviewed} submission(s) {decision}.", messages.SUCCESS)

    @admin.action(description="Approve selected pending submissions")
    def approve(self, request, queryset):
        self._review(request, queryset, SubmissionStatus.APPROVED)

    @admin.action(description="Reject selected pending submissions")
    def reject(self, request, queryset):
        self._review(request, queryset, SubmissionStatus.REJECTED)


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ["email", "subject", "is_resolved", "created_at"]
    list_filter = ["is_resolved", "subject"]
    search_fields = ["email", "name", "message"]
    readonly_fields = ["name", "email", "subject", "message", "resolved_by", "resolved_at", "created_at", "updated_at"]
    actions = ["mark_resolved"]

    @admin.action(description="Mark selected messages resolved")
    def mark_resolved(self, request, queryset):
        for message in queryset.filter(is_resolved=False):
            set_contact_message_resolved(message=message, resolved=True, moderator=request.user)

from django.db import transaction
from django.utils import timezone

from apps.accounts.tasks import send_email
from apps.common.exceptions import ConflictError

from .images import SanitizedImage
from .models import ContactMessage, SubmissionPhoto, SubmissionStatus, TempleSubmission


@transaction.atomic
def submit_temple(*, data: dict, photos: list[SanitizedImage], user=None) -> TempleSubmission:
    if user is not None and user.is_authenticated:
        data.setdefault("submitter_name", user.full_name or user.email)
        data.setdefault("submitter_email", user.email)
    submission = TempleSubmission(**data, submitted_by=user if user is not None and user.is_authenticated else None)
    submission.full_clean()
    submission.save()
    for photo in photos:
        SubmissionPhoto.objects.create(submission=submission, image=photo.file, content_type=photo.content_type)
    return submission


@transaction.atomic
def review_submission(*, submission_id, reviewer, decision: str, notes: str = "") -> TempleSubmission:
    # Lock the row so two moderators cannot review the same submission concurrently.
    submission = TempleSubmission.objects.select_for_update().get(pk=submission_id)
    if submission.status != SubmissionStatus.PENDING:
        raise ConflictError("This submission has already been reviewed.", code="already_reviewed")
    submission.status = decision
    submission.review_notes = notes
    submission.reviewed_by = reviewer
    submission.reviewed_at = timezone.now()
    submission.save(update_fields=["status", "review_notes", "reviewed_by", "reviewed_at", "updated_at"])
    _notify_submitter(submission)
    return submission


def _notify_submitter(submission: TempleSubmission) -> None:
    outcome = (
        "has been approved and will be added to the directory"
        if submission.status == SubmissionStatus.APPROVED
        else "could not be accepted"
    )
    body = (
        f"Namaste {submission.submitter_name},\n\nThank you for suggesting {submission.temple_name}. Your submission {outcome}."
    )
    if submission.review_notes:
        body += f"\n\nNotes from our editors:\n{submission.review_notes}"
    transaction.on_commit(lambda: send_email.enqueue("Your OurTemples submission", body, submission.submitter_email))


def send_contact_message(*, data: dict) -> ContactMessage:
    message = ContactMessage(**data)
    message.full_clean()
    message.save()
    return message


def set_contact_message_resolved(*, message: ContactMessage, resolved: bool, moderator) -> ContactMessage:
    message.is_resolved = resolved
    message.resolved_by = moderator if resolved else None
    message.resolved_at = timezone.now() if resolved else None
    message.save(update_fields=["is_resolved", "resolved_by", "resolved_at", "updated_at"])
    return message

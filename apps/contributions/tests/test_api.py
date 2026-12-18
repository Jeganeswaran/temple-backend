import pytest
from django.core import mail
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

from apps.contributions.models import ContactMessage, SubmissionStatus, TempleSubmission
from apps.temples.tests.factories import DeityFactory, RegionFactory

from .test_images import make_image

pytestmark = pytest.mark.django_db
SUBMISSIONS = reverse("v1:submission-list")
CONTACT = reverse("v1:contact-message-list")


@pytest.fixture
def form(db):
    DeityFactory(code="Murugan")
    RegionFactory(code="south")
    return {
        "temple_name": "Swamimalai Murugan Temple",
        "city": "Swamimalai",
        "state": "Tamil Nadu",
        "deity": "Murugan",
        "region": "south",
        "description": "One of the six abodes of Murugan.",
        "submitter_name": "Kavya",
        "submitter_email": "kavya@example.com",
    }


def submit(client, data, photos=()):
    return client.post(SUBMISSIONS, {**data, "photos": list(photos)}, format="multipart")


class TestSubmit:
    def test_anonymous_submission_with_photos(self, api_client, form):
        response = submit(api_client, form, [make_image(exif_gps=True), make_image("PNG")])
        assert response.status_code == 201, response.json()
        data = response.json()["data"]
        assert data["status"] == "pending" and data["deity"] == "Murugan"
        assert len(data["photos"]) == 2
        submission = TempleSubmission.objects.get()
        assert submission.submitted_by is None
        stored = submission.photos.first().image.name
        assert stored.startswith(f"submissions/{submission.pk}/") and "photo" not in stored.rsplit("/", 1)[-1]

    def test_anonymous_must_identify(self, api_client, form):
        response = submit(api_client, {k: v for k, v in form.items() if not k.startswith("submitter_")})
        assert response.status_code == 400
        assert set(response.json()["errors"]) == {"submitter_name", "submitter_email"}

    def test_signed_in_user_defaults_identity(self, user_client, user, form):
        response = submit(user_client, {k: v for k, v in form.items() if not k.startswith("submitter_")})
        assert response.status_code == 201
        assert response.json()["data"]["submitter_email"] == user.email
        assert TempleSubmission.objects.get().submitted_by == user

    def test_rejects_fake_image(self, api_client, form):
        from django.core.files.uploadedfile import SimpleUploadedFile

        fake = SimpleUploadedFile("temple.jpg", b"not really a jpeg", content_type="image/jpeg")
        response = submit(api_client, form, [fake])
        assert response.status_code == 400 and "photos" in response.json()["errors"]
        assert not TempleSubmission.objects.exists()

    def test_rejects_too_many_photos(self, api_client, form, settings):
        response = submit(api_client, form, [make_image() for _ in range(settings.SUBMISSION_MAX_PHOTOS + 1)])
        assert response.status_code == 400

    def test_unknown_deity(self, api_client, form):
        assert submit(api_client, {**form, "deity": "Zeus"}).status_code == 400

    def test_submissions_are_throttled(self, api_client, form, monkeypatch):
        monkeypatch.setitem(SimpleRateThrottle.THROTTLE_RATES, "submissions", "1/hour")
        assert submit(api_client, form).status_code == 201
        assert submit(api_client, form).status_code == 429


@pytest.fixture
def submissions(user, other_user, form):
    mine = TempleSubmission.objects.create(**{**form, "deity": None, "region": None}, submitted_by=user)
    theirs = TempleSubmission.objects.create(
        **{**form, "deity": None, "region": None, "temple_name": "Other"}, submitted_by=other_user
    )
    return mine, theirs


class TestVisibility:
    def test_anonymous_cannot_list(self, api_client):
        assert api_client.get(SUBMISSIONS).status_code == 401

    def test_members_see_only_their_own(self, user_client, submissions):
        mine, theirs = submissions
        assert [s["id"] for s in user_client.get(SUBMISSIONS).json()["data"]] == [str(mine.pk)]
        assert user_client.get(reverse("v1:submission-detail", kwargs={"pk": theirs.pk})).status_code == 404

    def test_moderators_see_all_and_filter(self, moderator_client, submissions):
        assert len(moderator_client.get(SUBMISSIONS).json()["data"]) == 2
        assert moderator_client.get(SUBMISSIONS, {"status": "approved"}).json()["data"] == []


class TestReview:
    def review_url(self, submission):
        return reverse("v1:submission-review", kwargs={"pk": submission.pk})

    def test_member_cannot_review(self, user_client, submissions):
        assert user_client.post(self.review_url(submissions[0]), {"decision": "approved"}).status_code == 403

    def test_moderator_approves_once_and_submitter_is_notified(
        self, moderator_client, moderator, submissions, django_capture_on_commit_callbacks
    ):
        submission = submissions[0]
        with django_capture_on_commit_callbacks(execute=True):
            response = moderator_client.post(self.review_url(submission), {"decision": "approved", "notes": "Lovely!"})
        assert response.status_code == 200
        assert response.json()["data"]["status"] == "approved"
        assert response.json()["data"]["reviewed_by"] == moderator.email
        assert mail.outbox[-1].to == [submission.submitter_email] and "Lovely!" in mail.outbox[-1].body

        again = moderator_client.post(self.review_url(submission), {"decision": "rejected"})
        assert again.status_code == 409 and again.json()["code"] == "already_reviewed"
        submission.refresh_from_db()
        assert submission.status == SubmissionStatus.APPROVED

    def test_invalid_decision(self, moderator_client, submissions):
        assert moderator_client.post(self.review_url(submissions[0]), {"decision": "pending"}).status_code == 400


class TestPhotos:
    def test_owner_and_moderator_can_download_others_cannot(self, form, user, other_user, moderator):
        owner = APIClient()
        owner.force_authenticate(user)
        submit(owner, {k: v for k, v in form.items() if not k.startswith("submitter_")}, [make_image()])
        photo_url = owner.get(SUBMISSIONS).json()["data"][0]["photos"][0]["url"]

        response = owner.get(photo_url)
        assert response.status_code == 200 and response["Content-Type"] == "image/jpeg"
        assert b"".join(response.streaming_content)[:2] == b"\xff\xd8"

        stranger = APIClient()
        stranger.force_authenticate(other_user)
        assert stranger.get(photo_url).status_code == 404
        assert APIClient().get(photo_url).status_code == 401
        mod = APIClient()
        mod.force_authenticate(moderator)
        assert mod.get(photo_url).status_code == 200


class TestContact:
    payload = {"name": "Ravi", "email": "ravi@example.com", "subject": "correction", "message": "Timings changed."}

    def test_anyone_can_send_and_nothing_is_echoed(self, api_client, db):
        response = api_client.post(CONTACT, self.payload)
        assert response.status_code == 201
        assert response.json()["data"] is None
        assert ContactMessage.objects.get().subject == "correction"

    def test_invalid_subject(self, api_client, db):
        assert api_client.post(CONTACT, {**self.payload, "subject": "spam"}).status_code == 400

    def test_only_moderators_read(self, api_client, user_client, moderator_client, db):
        api_client.post(CONTACT, self.payload)
        assert user_client.get(CONTACT).status_code == 403
        assert len(moderator_client.get(CONTACT).json()["data"]) == 1

    def test_moderator_resolves(self, api_client, moderator_client, moderator, db):
        api_client.post(CONTACT, self.payload)
        message = ContactMessage.objects.get()
        url = reverse("v1:contact-message-detail", kwargs={"pk": message.pk})
        response = moderator_client.patch(url, {"is_resolved": True, "message": "tampered"})
        assert response.status_code == 200
        message.refresh_from_db()
        assert message.is_resolved and message.resolved_by == moderator and message.message == "Timings changed."

from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.contributions.images import InvalidImage, sanitize_image


def make_image(fmt="JPEG", size=(32, 24), exif_gps=False, name=None) -> SimpleUploadedFile:
    image = Image.new("RGB", size, "orange")
    buffer = BytesIO()
    kwargs = {}
    if exif_gps:
        exif = Image.Exif()
        exif[0x8825] = {1: "N", 2: (13.0, 40.0, 59.0)}  # GPSInfo
        exif[0x0110] = "Secret Phone"  # camera model
        kwargs["exif"] = exif
    image.save(buffer, format=fmt, **kwargs)
    return SimpleUploadedFile(name or f"photo.{fmt.lower()}", buffer.getvalue(), content_type=f"image/{fmt.lower()}")


def test_strips_exif_metadata():
    upload = make_image(exif_gps=True)
    assert Image.open(upload).getexif()  # precondition: metadata present
    upload.seek(0)
    result = sanitize_image(upload)
    with Image.open(BytesIO(result.file.read())) as cleaned:
        assert not cleaned.getexif()
        assert cleaned.size == (32, 24)
    assert result.content_type == "image/jpeg"


@pytest.mark.parametrize("fmt, content_type", [("PNG", "image/png"), ("WEBP", "image/webp")])
def test_accepts_allowed_formats(fmt, content_type):
    assert sanitize_image(make_image(fmt)).content_type == content_type


def test_rejects_non_images_even_with_image_extension():
    with pytest.raises(InvalidImage):
        sanitize_image(SimpleUploadedFile("evil.jpg", b"<?php echo 'hi'; ?>", content_type="image/jpeg"))


def test_rejects_disallowed_formats():
    with pytest.raises(InvalidImage):
        sanitize_image(make_image("GIF"))


def test_rejects_oversized_files(settings):
    settings.SUBMISSION_MAX_PHOTO_BYTES = 10
    with pytest.raises(InvalidImage, match="at most"):
        sanitize_image(make_image())

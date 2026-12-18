"""
Upload hardening for user photos: verify the bytes really are an allowed image type,
bound the pixel count, and re-encode — which also strips EXIF metadata such as GPS location.
"""

from dataclasses import dataclass
from io import BytesIO

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG": ("image/jpeg", ".jpg"), "PNG": ("image/png", ".png"), "WEBP": ("image/webp", ".webp")}
MAX_PIXELS = 40_000_000  # ~ 8000 x 5000


class InvalidImage(ValueError):
    pass


@dataclass(frozen=True)
class SanitizedImage:
    file: ContentFile
    content_type: str


def sanitize_image(upload: UploadedFile) -> SanitizedImage:
    if upload.size > settings.SUBMISSION_MAX_PHOTO_BYTES:
        raise InvalidImage(f"Each photo must be at most {settings.SUBMISSION_MAX_PHOTO_BYTES // (1024 * 1024)} MB.")
    try:
        upload.seek(0)
        with Image.open(upload) as probe:
            image_format = probe.format
            width, height = probe.size
            probe.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise InvalidImage("Upload a valid JPEG, PNG or WebP image.") from exc
    if image_format not in ALLOWED_FORMATS:
        raise InvalidImage("Upload a valid JPEG, PNG or WebP image.")
    if width * height > MAX_PIXELS:
        raise InvalidImage("This image is too large.")

    upload.seek(0)
    with Image.open(upload) as image:
        image = ImageOps.exif_transpose(image)  # bake in orientation before metadata is dropped
        if image_format == "JPEG" and image.mode not in ("RGB", "L"):
            image = image.convert("RGB")
        buffer = BytesIO()
        options = {"quality": 88, "optimize": True} if image_format in ("JPEG", "WEBP") else {"optimize": True}
        image.save(buffer, format=image_format, **options)  # no exif= argument -> metadata stripped

    content_type, extension = ALLOWED_FORMATS[image_format]
    return SanitizedImage(ContentFile(buffer.getvalue(), name=f"photo{extension}"), content_type)

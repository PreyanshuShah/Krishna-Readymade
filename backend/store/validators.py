import re
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

MAX_IMAGE_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
MAX_IMAGE_DIMENSION = 4096
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP", "GIF"}
ALLOWED_URL_SCHEMES = {"http", "https"}
NEPAL_PHONE_RE = re.compile(r"^(?:\+?977[-\s]?)?(9[678]\d{8})$")

# Guard against decompression bombs while keeping standard product photos working.
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_DIMENSION * MAX_IMAGE_DIMENSION


def validate_uploaded_image(uploaded_file):
    if not uploaded_file:
        return uploaded_file

    size = getattr(uploaded_file, "size", 0) or 0
    if size > MAX_IMAGE_FILE_SIZE:
        raise ValidationError("Image file must be 5 MB or smaller.")

    extension = Path(getattr(uploaded_file, "name", "") or "").suffix.lower()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError("Only JPG, JPEG, PNG, WEBP, and GIF images are allowed.")

    try:
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as img:
            image_format = (img.format or "").upper()
            width, height = img.size
            if image_format not in ALLOWED_IMAGE_FORMATS:
                raise ValidationError("Unsupported image format. Upload a JPG, PNG, WEBP, or GIF image.")
            if width < 1 or height < 1 or width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
                raise ValidationError(
                    f"Image dimensions must be between 1x1 and {MAX_IMAGE_DIMENSION}x{MAX_IMAGE_DIMENSION} pixels."
                )
            img.verify()
    except ValidationError:
        raise
    except (Image.DecompressionBombError, UnidentifiedImageError, OSError, ValueError):
        raise ValidationError("Upload a valid image file.")
    finally:
        try:
            uploaded_file.seek(0)
        except (OSError, ValueError):
            pass

    return uploaded_file


def validate_safe_url(value, allow_blank=True):
    cleaned = str(value or "").strip()
    if not cleaned:
        if allow_blank:
            return ""
        raise ValidationError("This URL is required.")

    if any(ch in cleaned for ch in ("\r", "\n", "\x00", "\\")):
        raise ValidationError("Enter a valid relative path or http(s) URL.")

    if cleaned.startswith("/"):
        if cleaned.startswith("//"):
            raise ValidationError("Protocol-relative URLs are not allowed.")
        return cleaned

    parts = urlsplit(cleaned)
    if parts.scheme.lower() not in ALLOWED_URL_SCHEMES or not parts.netloc:
        raise ValidationError("Only relative paths (starting with '/') or http/https URLs are allowed.")

    return cleaned


def is_safe_url(value):
    try:
        validate_safe_url(value, allow_blank=True)
        return True
    except ValidationError:
        return False


def validate_nepal_phone(value):
    raw = str(value or "").strip()
    compact = re.sub(r"[-\s]+", "", raw)
    match = NEPAL_PHONE_RE.match(compact)
    if not match:
        raise ValidationError(
            "Enter a valid Nepal mobile number (10 digits starting with 96, 97, or 98, optionally prefixed with +977)."
        )
    return match.group(1)

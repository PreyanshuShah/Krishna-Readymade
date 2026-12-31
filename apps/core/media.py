import logging

from django.core.files.storage import FileSystemStorage, default_storage
from django.db import transaction

logger = logging.getLogger("apps.core.media")

# Shared fallback images that must never be deleted by product/drop lifecycle cleanup.
PROTECTED_FALLBACK_MEDIA = frozenset({"products/cap2.jpeg", "drops/cap2.jpeg"})


def _is_local_storage(storage):
    return isinstance(storage, FileSystemStorage)


def media_file_url(name):
    if not name:
        return ""

    normalized_name = str(name).lstrip("/")
    try:
        # On remote storage (e.g. Cloudinary), avoid an extra HTTP HEAD call per render.
        if _is_local_storage(default_storage) and not default_storage.exists(normalized_name):
            return ""
        return default_storage.url(normalized_name)
    except (OSError, ValueError):
        return ""


def stored_image_url(image, fallback=""):
    if not image or not image.name:
        return media_file_url(fallback)

    try:
        if _is_local_storage(image.storage) and not image.storage.exists(image.name):
            return media_file_url(fallback)
        return image.url
    except (OSError, ValueError):
        return media_file_url(fallback)


def delete_stored_file(storage, name):
    """Safely delete a replaced/removed uploaded file unless it is a protected fallback."""
    if not storage or not name:
        return False

    normalized_name = str(name).lstrip("/")
    if normalized_name in PROTECTED_FALLBACK_MEDIA:
        return False

    try:
        storage.delete(normalized_name)
        return True
    except Exception:
        logger.exception("Failed to delete media file '%s' from storage.", normalized_name)
        return False


def schedule_media_delete(storage, name):
    """Delete an obsolete media file only after the enclosing DB transaction commits."""
    if not storage or not name:
        return
    normalized_name = str(name).lstrip("/")
    if normalized_name in PROTECTED_FALLBACK_MEDIA:
        return
    transaction.on_commit(lambda: delete_stored_file(storage, normalized_name))

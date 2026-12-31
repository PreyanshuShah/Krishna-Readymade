import json
import os
import subprocess
import sys
import tempfile
from io import BytesIO
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, TransactionTestCase, override_settings
from PIL import Image

from apps.core.media import (
    PROTECTED_FALLBACK_MEDIA,
    delete_stored_file,
    media_file_url,
    stored_image_url,
)
from apps.store.models import NewDrop, Product


def _make_png_bytes(color="red"):
    buf = BytesIO()
    Image.new("RGB", (16, 16), color=color).save(buf, format="PNG")
    buf.seek(0)
    return buf.getvalue()


def _eval_prod_settings(env_overrides):
    """Import config.settings.production in a fresh subprocess to mirror Gunicorn boot."""
    env = {
        "PATH": os.environ.get("PATH", ""),
        "DJANGO_SECRET_KEY": "x" * 60,
        "DJANGO_ALLOWED_HOSTS": "krishna.onrender.com",
    }
    env.update(env_overrides)
    probe = (
        "import json; from config.settings import production as p; "
        "print(json.dumps({"
        "'debug': p.DEBUG, "
        "'serve_media': p.SERVE_MEDIA_FILES, "
        "'db_engine': p.DATABASES['default']['ENGINE'], "
        "'db_sslmode': p.DATABASES['default'].get('OPTIONS', {}).get('sslmode'), "
        "'default_storage': p.STORAGES['default']['BACKEND'], "
        "'static_storage': p.STORAGES['staticfiles']['BACKEND'], "
        "'installed_apps': p.INSTALLED_APPS, "
        "'allowed_hosts': p.ALLOWED_HOSTS, "
        "'csrf_origins': p.CSRF_TRUSTED_ORIGINS, "
        "'cloudinary_configured': p.CLOUDINARY_CONFIGURED, "
        "'cloudinary_storage': getattr(p, 'CLOUDINARY_STORAGE', {})"
        "}))"
    )
    return subprocess.run(
        [sys.executable, "-c", probe],
        env=env,
        capture_output=True,
        text=True,
    )


class ProductionConfigFailClosedTests(TestCase):
    def test_render_requires_database_url(self):
        proc = _eval_prod_settings(
            {
                "RENDER": "true",
                "CLOUDINARY_URL": "cloudinary://key:secret@demo",
            }
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("ImproperlyConfigured", proc.stderr)
        self.assertIn("DATABASE_URL", proc.stderr)

    def test_render_requires_cloudinary_credentials(self):
        proc = _eval_prod_settings(
            {
                "RENDER": "true",
                "DATABASE_URL": "postgresql://user:pass@ep-demo.neon.tech/neondb?sslmode=require",
            }
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("ImproperlyConfigured", proc.stderr)
        self.assertIn("Cloudinary", proc.stderr)

    def test_render_full_free_stack_uses_neon_cloudinary_and_whitenoise(self):
        proc = _eval_prod_settings(
            {
                "RENDER": "true",
                "RENDER_EXTERNAL_HOSTNAME": "krishna-readymade.onrender.com",
                "DATABASE_URL": "postgresql://user:pass@ep-demo.neon.tech/neondb?sslmode=require",
                "CLOUDINARY_URL": "cloudinary://12345:abcde@krishna-demo",
            }
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertFalse(data["debug"])
        self.assertFalse(data["serve_media"])
        self.assertEqual(data["db_engine"], "django.db.backends.postgresql")
        self.assertEqual(data["db_sslmode"], "require")
        self.assertEqual(
            data["default_storage"],
            "cloudinary_storage.storage.MediaCloudinaryStorage",
        )
        self.assertEqual(
            data["static_storage"],
            "whitenoise.storage.CompressedManifestStaticFilesStorage",
        )
        self.assertIn("cloudinary_storage", data["installed_apps"])
        self.assertIn("cloudinary", data["installed_apps"])
        self.assertLess(
            data["installed_apps"].index("django.contrib.staticfiles"),
            data["installed_apps"].index("cloudinary_storage"),
        )
        self.assertIn("krishna-readymade.onrender.com", data["allowed_hosts"])
        self.assertIn("https://krishna-readymade.onrender.com", data["csrf_origins"])

    def test_separate_cloudinary_vars_supported_with_https(self):
        proc = _eval_prod_settings(
            {
                "RENDER": "true",
                "DATABASE_URL": "postgresql://user:pass@ep-demo.neon.tech/neondb",
                "CLOUDINARY_CLOUD_NAME": "krishna-demo",
                "CLOUDINARY_API_KEY": "12345",
                "CLOUDINARY_API_SECRET": "abcde",
            }
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["cloudinary_configured"])
        self.assertTrue(data["cloudinary_storage"]["SECURE"])
        self.assertEqual(data["cloudinary_storage"]["CLOUD_NAME"], "krishna-demo")
        self.assertFalse(data["serve_media"])


class CloudinaryStorageBehaviorTests(TestCase):
    def test_stored_image_url_skips_remote_exists_check(self):
        remote_storage = MagicMock()
        remote_storage.exists.side_effect = AssertionError(
            "exists() must not be called on remote storage!"
        )
        fake_image = MagicMock()
        fake_image.name = "products/tee-123"
        fake_image.storage = remote_storage
        fake_image.url = "https://res.cloudinary.com/demo/image/upload/products/tee-123"

        self.assertEqual(
            stored_image_url(fake_image, fallback="products/cap2.jpeg"),
            "https://res.cloudinary.com/demo/image/upload/products/tee-123",
        )
        remote_storage.exists.assert_not_called()

    def test_media_file_url_skips_remote_exists_check(self):
        remote_storage = MagicMock()
        remote_storage.exists.side_effect = AssertionError(
            "exists() must not be called on remote storage!"
        )
        remote_storage.url.return_value = (
            "https://res.cloudinary.com/demo/image/upload/products/cap2.jpeg"
        )
        with patch("apps.core.media.default_storage", remote_storage):
            url = media_file_url("products/cap2.jpeg")
        self.assertEqual(
            url, "https://res.cloudinary.com/demo/image/upload/products/cap2.jpeg"
        )
        remote_storage.exists.assert_not_called()

    def test_cloudinary_storage_save_url_and_delete_mocked(self):
        with patch.dict(
            os.environ,
            {"CLOUDINARY_URL": "cloudinary://12345:abcde@krishna-demo"},
            clear=False,
        ):
            from cloudinary_storage.storage import MediaCloudinaryStorage

            storage = MediaCloudinaryStorage()
            with patch(
                "cloudinary.uploader.upload",
                return_value={"public_id": "products/sample_tee_abc"},
            ) as mock_upload:
                saved_name = storage._save(
                    "products/sample_tee.png",
                    SimpleUploadedFile("sample_tee.png", _make_png_bytes(), "image/png"),
                )
            self.assertEqual(saved_name, "products/sample_tee_abc")
            self.assertTrue(mock_upload.called)

            url = storage.url(saved_name)
            self.assertIn("res.cloudinary.com", url)
            self.assertIn("products/sample_tee_abc", url)

            with patch(
                "cloudinary.uploader.destroy", return_value={"result": "ok"}
            ) as mock_destroy:
                self.assertTrue(storage.delete(saved_name))
            mock_destroy.assert_called_once_with(
                "products/sample_tee_abc", invalidate=True, resource_type="image"
            )

    def test_delete_stored_file_protects_fallbacks_and_swallows_errors(self):
        storage = MagicMock()
        for protected in PROTECTED_FALLBACK_MEDIA:
            self.assertFalse(delete_stored_file(storage, protected))
        storage.delete.assert_not_called()

        storage.delete.side_effect = RuntimeError("Cloudinary timeout")
        self.assertFalse(delete_stored_file(storage, "products/custom_123"))


class MediaLifecycleApiTests(TransactionTestCase):
    def setUp(self):
        self._tmp_media = tempfile.TemporaryDirectory()
        self._media_override = override_settings(MEDIA_ROOT=self._tmp_media.name)
        self._media_override.enable()
        self.addCleanup(self._media_override.disable)
        self.addCleanup(self._tmp_media.cleanup)
        self.staff_user = get_user_model().objects.create_user(
            username="media_staff",
            password="StaffStrongPassword123!",
            is_staff=True,
        )
        self.client.force_login(self.staff_user)

    def test_product_upload_replace_and_delete_cleans_obsolete_media(self):
        img1 = SimpleUploadedFile("one.png", _make_png_bytes("red"), "image/png")
        img2 = SimpleUploadedFile("two.png", _make_png_bytes("blue"), "image/png")

        with patch("apps.core.media.delete_stored_file") as mock_del:
            create_res = self.client.post(
                "/api/products/",
                {
                    "name": "Lifecycle Tee",
                    "category": "tshirts",
                    "price": "1200",
                    "sizes": "M,L",
                    "image": img1,
                },
            )
            self.assertEqual(create_res.status_code, 201)
            product = Product.objects.get(id=create_res.json()["id"])
            first_name = product.image.name
            self.assertTrue(first_name)
            mock_del.assert_not_called()

            update_res = self.client.post(
                f"/api/products/{product.id}/",
                {
                    "name": "Lifecycle Tee Updated",
                    "category": "tshirts",
                    "price": "1300",
                    "sizes": "M,L",
                    "image": img2,
                },
            )
            self.assertEqual(update_res.status_code, 200)
            product.refresh_from_db()
            second_name = product.image.name
            self.assertNotEqual(first_name, second_name)
            mock_del.assert_called_once()
            self.assertEqual(mock_del.call_args.args[1], first_name)

            mock_del.reset_mock()
            del_res = self.client.delete(f"/api/products/{product.id}/")
            self.assertEqual(del_res.status_code, 204)
            mock_del.assert_called_once()
            self.assertEqual(mock_del.call_args.args[1], second_name)

    def test_new_drop_replace_cleans_obsolete_media(self):
        drop = NewDrop.objects.create(title="Test Drop")
        img1 = SimpleUploadedFile("drop1.png", _make_png_bytes("green"), "image/png")
        img2 = SimpleUploadedFile("drop2.png", _make_png_bytes("black"), "image/png")

        with patch("apps.core.media.delete_stored_file") as mock_del:
            res1 = self.client.post(
                "/api/new-drop/",
                {
                    "title": "Test Drop",
                    "season": "SS26",
                    "season_code": "SS26",
                    "description": "Fresh drop.",
                    "features": "Soft cotton",
                    "badge": "NEW",
                    "visual_number": "26",
                    "icon": "K",
                    "button_text": "SHOP",
                    "image": img1,
                },
            )
            self.assertEqual(res1.status_code, 200)
            drop.refresh_from_db()
            first_name = drop.image.name
            mock_del.assert_not_called()

            res2 = self.client.post(
                "/api/new-drop/",
                {
                    "title": "Test Drop 2",
                    "season": "SS26",
                    "season_code": "SS26",
                    "description": "Updated drop.",
                    "features": "Soft cotton",
                    "badge": "NEW",
                    "visual_number": "26",
                    "icon": "K",
                    "button_text": "SHOP",
                    "image": img2,
                },
            )
            self.assertEqual(res2.status_code, 200)
            drop.refresh_from_db()
            self.assertNotEqual(first_name, drop.image.name)
            mock_del.assert_called_once()
            self.assertEqual(mock_del.call_args.args[1], first_name)

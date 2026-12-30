import importlib
import json
import tempfile
from io import BytesIO, StringIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import clear_url_caches
from PIL import Image

from config import urls as project_urls

from apps.inventory.services import sync_product_size_stocks
from apps.orders.services import transition_order_status
from apps.store.models import (
    CartItem,
    NewDrop,
    Notification,
    Order,
    OrderItem,
    Product,
    ProductStock,
    WishlistItem,
)


@override_settings(
    DEBUG=False,
    SERVE_MEDIA_FILES=True,
    MEDIA_URL="/media/",
)
class MediaRouteTests(TestCase):
    def setUp(self):
        importlib.reload(project_urls)
        clear_url_caches()

    def tearDown(self):
        importlib.reload(project_urls)
        clear_url_caches()

    def test_media_route_serves_file_when_enabled(self):
        response = Client().get("/media/products/cap2.jpeg")

        self.assertEqual(response.status_code, 200)



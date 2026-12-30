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


class EndToEndLaunchTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user(
            username="launch_staff",
            password="StaffStrongPassword123!",
            is_staff=True,
        )
        self.product = Product.objects.create(
            name="Heritage Linen Shirt",
            slug="heritage-linen-shirt",
            category="shirts",
            description="Lightweight linen shirt crafted for Nepal summers.",
            price=2200,
            old_price=2800,
            sizes="M,L,XL",
            colors="Ivory,Navy",
            stock_status="In stock",
            is_active=True,
        )
        sync_product_size_stocks(self.product, size_stock_map={"M": 3, "L": 0, "XL": 2})

    def test_health_robots_sitemap_and_seo_metadata(self):
        health = self.client.get("/health/")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json(), {"status": "ok", "database": "ok"})

        robots = self.client.get("/robots.txt")
        self.assertEqual(robots.status_code, 200)
        self.assertContains(robots, "Disallow: /dashboard/")
        self.assertContains(robots, "Disallow: /checkout/")
        self.assertContains(robots, "sitemap.xml")

        sitemap = self.client.get("/sitemap.xml")
        self.assertEqual(sitemap.status_code, 200)
        self.assertContains(sitemap, f"/products/{self.product.slug}/")
        self.assertContains(sitemap, "/shipping-policy/")

        home = self.client.get("/")
        self.assertContains(home, 'name="description"')
        self.assertContains(home, 'property="og:title"')
        self.assertContains(home, "application/ld+json")
        self.assertContains(home, "homepage-collection.")
        self.assertContains(home, "favicon.")

        detail = self.client.get(f"/products/{self.product.slug}/")
        self.assertContains(detail, "Heritage Linen Shirt")
        self.assertContains(detail, "application/ld+json")
        self.assertContains(detail, '"priceCurrency": "NPR"')

    def test_complete_11_step_customer_and_staff_journey(self):
        # 1. Register customer account (must NOT get staff/superuser privileges).
        reg = self.client.post(
            "/register/",
            {
                "username": "e2e_customer",
                "password1": "CustomerStrong123!",
                "password2": "CustomerStrong123!",
            },
        )
        self.assertEqual(reg.status_code, 302)
        customer = get_user_model().objects.get(username="e2e_customer")
        self.assertFalse(customer.is_staff)
        self.assertFalse(customer.is_superuser)

        # Logout via POST, then 2. Log in.
        self.assertEqual(self.client.post("/logout/").status_code, 302)
        login_res = self.client.post(
            "/login/",
            {"username": "e2e_customer", "password": "CustomerStrong123!"},
        )
        self.assertEqual(login_res.status_code, 302)

        # 3. Browse products.
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertContains(self.client.get("/shop/"), self.product.name)
        detail = self.client.get(f"/products/{self.product.slug}/")
        self.assertContains(detail, "Add to Cart")

        # 4. Select size M (in stock) and reject out-of-stock size L.
        oos_add = self.client.post(
            "/api/cart/",
            data=json.dumps({"product_id": self.product.id, "size": "L", "quantity": 1}),
            content_type="application/json",
        )
        self.assertEqual(oos_add.status_code, 400)

        # 5. Add 2 units of size M to cart.
        add = self.client.post(
            "/api/cart/",
            data=json.dumps({"product_id": self.product.id, "size": "M", "quantity": 2}),
            content_type="application/json",
        )
        self.assertEqual(add.status_code, 200)
        self.assertContains(self.client.get("/cart/"), "NPR 4400")

        # 6. Complete checkout using COD (invalid phone fails first).
        bad_checkout = self.client.post(
            "/checkout/",
            {
                "full_name": "E2E Shopper",
                "phone": "bad-phone",
                "province": "Bagmati",
                "district": "Kathmandu",
                "municipality": "Kathmandu Metropolitan City",
                "ward_number": "1",
                "street_address": "Thamel",
                "payment_method": "cod",
                "idempotency_key": "e2e-order-key",
            },
        )
        self.assertEqual(bad_checkout.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)

        ok_checkout = self.client.post(
            "/checkout/",
            {
                "full_name": "E2E Shopper",
                "phone": "9841000000",
                "email": "shopper@example.com",
                "province": "Bagmati",
                "district": "Kathmandu",
                "municipality": "Kathmandu Metropolitan City",
                "ward_number": "1",
                "street_address": "Thamel",
                "payment_method": "cod",
                "idempotency_key": "e2e-order-key",
            },
        )
        self.assertEqual(ok_checkout.status_code, 302)

        # 7. Confirm order creation & stock reduced (3 -> 1).
        order = Order.objects.get(user=customer)
        self.assertEqual(order.total_amount, 4400)
        self.assertEqual(ProductStock.objects.get(product=self.product, size="M").quantity, 1)
        confirmation = self.client.get(ok_checkout["Location"])
        self.assertContains(confirmation, order.order_number)

        # 8. View order history & 9. Track order status.
        self.assertContains(self.client.get("/orders/"), order.order_number)
        self.assertContains(self.client.get(f"/orders/{order.order_number}/"), "Pending")

        # Customer cannot access staff dashboard.
        self.assertEqual(self.client.get("/dashboard/").status_code, 302)

        # 10. Staff manages order and updates status.
        self.client.force_login(self.staff)
        self.assertContains(self.client.get("/dashboard/"), order.order_number)
        status_res = self.client.post(
            f"/dashboard/orders/{order.order_number}/",
            {"status": "delivered"},
        )
        self.assertEqual(status_res.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, "delivered")

        # Customer receives notification & sees updated status.
        self.client.force_login(customer)
        self.assertContains(self.client.get(f"/orders/{order.order_number}/"), "Delivered")
        self.assertTrue(Notification.objects.filter(user=customer, title__icontains="Delivered").exists())

        # 11. Cancel restores stock accurately (1 -> 3).
        self.client.force_login(self.staff)
        self.client.post(f"/dashboard/orders/{order.order_number}/", {"status": "cancelled"})
        self.assertEqual(ProductStock.objects.get(product=self.product, size="M").quantity, 3)

    def test_postgres_database_url_configuration_parses_cleanly(self):
        import dj_database_url

        parsed = dj_database_url.parse(
            "postgresql://sample_user:sample_pass@db.example.com:5432/krishna_db",
            conn_max_age=600,
            conn_health_checks=True,
        )
        self.assertEqual(parsed["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(parsed["NAME"], "krishna_db")
        self.assertEqual(parsed["CONN_MAX_AGE"], 600)
        self.assertTrue(parsed["CONN_HEALTH_CHECKS"])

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


class EcommerceOrderTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(username="staff_mgr", password="password", is_staff=True)
        self.customer = User.objects.create_user(username="ram_customer", password="password", email="ram@example.com")
        self.other_customer = User.objects.create_user(username="sita_customer", password="password")
        self.product = Product.objects.create(
            name="Classic Cotton Shirt",
            slug="classic-cotton-shirt",
            category="shirts",
            description="Breathable cotton shirt tailored for everyday wear.",
            price=1500,
            old_price=1900,
            sizes="S,M,L,XL",
            colors="White,Sky Blue",
            stock_status="In stock",
            is_active=True,
        )
        sync_product_size_stocks(self.product, size_stock_map={"S": 0, "M": 5, "L": 2, "XL": 4})

    def _valid_checkout_data(self, **overrides):
        data = {
            "full_name": "Ram Bahadur Thapa",
            "phone": "+977 9841234567",
            "email": "ram@example.com",
            "province": "Bagmati",
            "district": "Kathmandu",
            "municipality": "Kathmandu Metropolitan City",
            "ward_number": "10",
            "street_address": "New Baneshwor Chowk",
            "notes": "Call before arriving",
            "payment_method": "cod",
            "idempotency_key": "idem-key-001",
        }
        data.update(overrides)
        return data

    def test_product_detail_disables_out_of_stock_size(self):
        response = self.client.get(f"/products/{self.product.slug}/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.product.description)
        self.assertContains(response, 'data-size="S"')
        self.assertContains(response, "out-of-stock")

    def test_cart_api_enforces_size_stock_limits(self):
        self.client.force_login(self.customer)

        out_of_stock = self.client.post(
            "/api/cart/",
            data=json.dumps({"product_id": self.product.id, "size": "S", "quantity": 1}),
            content_type="application/json",
        )
        over_stock = self.client.post(
            "/api/cart/",
            data=json.dumps({"product_id": self.product.id, "size": "L", "quantity": 3}),
            content_type="application/json",
        )
        valid = self.client.post(
            "/api/cart/",
            data=json.dumps({"product_id": self.product.id, "size": "L", "quantity": 2}),
            content_type="application/json",
        )

        self.assertEqual(out_of_stock.status_code, 400)
        self.assertIn("out of stock", out_of_stock.json()["errors"]["quantity"].lower())
        self.assertEqual(over_stock.status_code, 400)
        self.assertIn("only 2", over_stock.json()["errors"]["quantity"].lower())
        self.assertEqual(valid.status_code, 200)

    def test_full_cod_checkout_creates_order_reduces_stock_and_clears_cart(self):
        self.client.force_login(self.customer)
        CartItem.objects.create(user=self.customer, product=self.product, size="M", quantity=2)

        # Include tampered client price/total fields to ensure server ignores them.
        response = self.client.post(
            "/checkout/",
            self._valid_checkout_data(total_amount="1", unit_price="1"),
        )

        self.assertEqual(response.status_code, 302)
        order = Order.objects.get(user=self.customer)
        self.assertTrue(order.order_number.startswith("KR-"))
        self.assertEqual(order.phone, "9841234567")
        self.assertEqual(order.subtotal, 3000)
        self.assertEqual(order.total_amount, 3000)
        self.assertEqual(order.payment_method, "cod")
        self.assertEqual(order.status, "pending")
        self.assertTrue(order.stock_deducted)
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.items.first().unit_price, 1500)
        self.assertEqual(CartItem.objects.filter(user=self.customer).count(), 0)
        self.assertEqual(ProductStock.objects.get(product=self.product, size="M").quantity, 3)

        confirmation = self.client.get(response["Location"])
        self.assertEqual(confirmation.status_code, 200)
        self.assertContains(confirmation, order.order_number)
        self.assertContains(confirmation, "NPR 3000")

    def test_checkout_prevents_overselling_and_leaves_stock_unchanged(self):
        self.client.force_login(self.customer)
        CartItem.objects.create(user=self.customer, product=self.product, size="L", quantity=5)

        response = self.client.post("/checkout/", self._valid_checkout_data())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Insufficient stock")
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(ProductStock.objects.get(product=self.product, size="L").quantity, 2)
        self.assertEqual(CartItem.objects.filter(user=self.customer).count(), 1)

    def test_duplicate_checkout_submission_is_idempotent(self):
        self.client.force_login(self.customer)
        CartItem.objects.create(user=self.customer, product=self.product, size="M", quantity=1)

        first = self.client.post("/checkout/", self._valid_checkout_data(idempotency_key="same-key"))
        # Simulate duplicate POST with same idempotency key after cart cleared.
        second = self.client.post("/checkout/", self._valid_checkout_data(idempotency_key="same-key"))

        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 302)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(ProductStock.objects.get(product=self.product, size="M").quantity, 4)

    def test_checkout_rejects_unimplemented_gateways_and_bad_nepal_phone(self):
        self.client.force_login(self.customer)
        CartItem.objects.create(user=self.customer, product=self.product, size="M", quantity=1)

        esewa = self.client.post("/checkout/", self._valid_checkout_data(payment_method="esewa"))
        khalti = self.client.post("/checkout/", self._valid_checkout_data(payment_method="khalti"))
        bad_phone = self.client.post("/checkout/", self._valid_checkout_data(phone="12345"))
        bad_ward = self.client.post("/checkout/", self._valid_checkout_data(ward_number="50"))

        self.assertContains(esewa, "Only Cash on Delivery")
        self.assertContains(khalti, "Only Cash on Delivery")
        self.assertContains(bad_phone, "valid Nepal mobile number")
        self.assertEqual(bad_ward.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)

    def test_order_access_is_restricted_to_owner_or_staff(self):
        self.client.force_login(self.customer)
        CartItem.objects.create(user=self.customer, product=self.product, size="M", quantity=1)
        self.client.post("/checkout/", self._valid_checkout_data())
        order = Order.objects.get(user=self.customer)

        # Other customer cannot see order detail or confirmation.
        self.client.force_login(self.other_customer)
        self.assertEqual(self.client.get(f"/orders/{order.order_number}/").status_code, 404)
        self.assertEqual(self.client.get(f"/orders/{order.order_number}/confirmation/").status_code, 404)
        # Other customer cannot open staff order dashboard.
        self.assertEqual(self.client.get("/dashboard/orders/").status_code, 302)

        # Owner can view their own order list and tracker.
        self.client.force_login(self.customer)
        self.assertContains(self.client.get("/orders/"), order.order_number)
        self.assertContains(self.client.get(f"/orders/{order.order_number}/"), order.order_number)

        # Staff can access dashboard orders and order detail.
        self.client.force_login(self.staff)
        self.assertContains(self.client.get("/dashboard/orders/"), order.order_number)
        self.assertContains(self.client.get(f"/dashboard/orders/{order.order_number}/"), order.order_number)

    def test_cancel_restores_stock_once_and_reopen_rededucts_stock(self):
        self.client.force_login(self.customer)
        CartItem.objects.create(user=self.customer, product=self.product, size="M", quantity=2)
        self.client.post("/checkout/", self._valid_checkout_data())
        order = Order.objects.get(user=self.customer)
        self.assertEqual(ProductStock.objects.get(product=self.product, size="M").quantity, 3)

        self.client.force_login(self.staff)
        # Cancel via staff dashboard.
        self.client.post(f"/dashboard/orders/{order.order_number}/", {"status": "cancelled"})
        order.refresh_from_db()
        self.assertEqual(order.status, "cancelled")
        self.assertFalse(order.stock_deducted)
        self.assertEqual(ProductStock.objects.get(product=self.product, size="M").quantity, 5)

        # Calling cancel again must NOT double-restore stock.
        transition_order_status(order, "cancelled")
        self.assertEqual(ProductStock.objects.get(product=self.product, size="M").quantity, 5)

        # Reopening to confirmed re-deducts stock atomically.
        self.client.post(f"/dashboard/orders/{order.order_number}/", {"status": "confirmed"})
        order.refresh_from_db()
        self.assertEqual(order.status, "confirmed")
        self.assertTrue(order.stock_deducted)
        self.assertEqual(ProductStock.objects.get(product=self.product, size="M").quantity, 3)

    def test_staff_can_search_and_filter_orders(self):
        self.client.force_login(self.customer)
        CartItem.objects.create(user=self.customer, product=self.product, size="M", quantity=1)
        self.client.post("/checkout/", self._valid_checkout_data())
        order = Order.objects.get(user=self.customer)

        self.client.force_login(self.staff)
        match = self.client.get(f"/dashboard/orders/?q={order.order_number}&status=pending")
        miss = self.client.get(f"/dashboard/orders/?q={order.order_number}&status=delivered")

        self.assertContains(match, order.order_number)
        self.assertEqual(list(match.context["orders"]), [order])
        self.assertContains(miss, "No orders found.")
        self.assertEqual(list(miss.context["orders"]), [])

    def test_product_api_supports_description_old_price_and_size_stocks(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            "/api/products/",
            data=json.dumps(
                {
                    "name": "Winter Hoodie",
                    "cat": "jackets",
                    "description": "Fleece-lined heavyweight hoodie.",
                    "price": 2500,
                    "old_price": 3200,
                    "sizes": "M,L,XL",
                    "size_stocks": {"M": 7, "L": 3, "XL": 0},
                }
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["description"], "Fleece-lined heavyweight hoodie.")
        self.assertEqual(data["old_price"], 3200)
        self.assertEqual(data["size_stocks"], {"L": 3, "M": 7, "XL": 0})
        self.assertEqual(data["total_stock"], 10)



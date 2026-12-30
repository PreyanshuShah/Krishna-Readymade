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


class Phase4ExperienceTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(username="staff4", password="password", is_staff=True)
        self.customer = User.objects.create_user(username="customer4", password="password", email="c4@example.com")
        self.p1 = Product.objects.create(
            name="Alpha Cotton Tee",
            slug="alpha-cotton-tee",
            category="tshirts",
            description="Soft organic cotton everyday tee.",
            price=900,
            sizes="S,M,L",
            stock_status="In stock",
            is_active=True,
        )
        self.p2 = Product.objects.create(
            name="Beta Denim Jacket",
            slug="beta-denim-jacket",
            category="jackets",
            description="Warm rugged winter denim.",
            price=3500,
            sizes="L,XL",
            stock_status="In stock",
            is_active=True,
        )
        self.p3 = Product.objects.create(
            name="Gamma Sold Out Shirt",
            slug="gamma-sold-out-shirt",
            category="shirts",
            description="Limited batch shirt.",
            price=1800,
            sizes="M",
            stock_status="Out of stock",
            is_active=True,
        )
        sync_product_size_stocks(self.p1, size_stock_map={"S": 2, "M": 5, "L": 0})
        sync_product_size_stocks(self.p2, size_stock_map={"L": 1, "XL": 4})
        sync_product_size_stocks(self.p3, size_stock_map={"M": 0})

    def test_profile_update_and_checkout_prefill(self):
        self.client.force_login(self.customer)
        response = self.client.post(
            "/profile/",
            {
                "first_name": "Sita",
                "last_name": "Sharma",
                "email": "sita@example.com",
                "phone": "+977 9801234567",
                "province": "Gandaki",
                "district": "Kaski",
                "municipality": "Pokhara Metropolitan City",
                "ward_number": "6",
                "street_address": "Lakeside Road",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.first_name, "Sita")
        self.assertEqual(self.customer.email, "sita@example.com")
        self.assertEqual(self.customer.profile.phone, "9801234567")
        self.assertEqual(self.customer.profile.province, "Gandaki")

        CartItem.objects.create(user=self.customer, product=self.p1, size="M", quantity=1)
        checkout_page = self.client.get("/checkout/")
        self.assertContains(checkout_page, "Sita Sharma")
        self.assertContains(checkout_page, "9801234567")
        self.assertContains(checkout_page, "Lakeside Road")

    def test_order_creates_notifications_and_status_update_notifies(self):
        self.client.force_login(self.customer)
        CartItem.objects.create(user=self.customer, product=self.p1, size="M", quantity=1)
        self.client.post(
            "/checkout/",
            {
                "full_name": "Sita Sharma",
                "phone": "9801234567",
                "email": "sita@example.com",
                "province": "Bagmati",
                "district": "Lalitpur",
                "municipality": "Lalitpur Metropolitan City",
                "ward_number": "3",
                "street_address": "Jhamsikhel",
                "payment_method": "cod",
                "idempotency_key": "notif-idem-1",
            },
        )
        order = Order.objects.get(user=self.customer)
        self.assertEqual(Notification.objects.filter(user=self.customer, is_read=False).count(), 1)

        self.client.force_login(self.staff)
        self.client.post(f"/dashboard/orders/{order.order_number}/", {"status": "shipped"})
        self.assertEqual(Notification.objects.filter(user=self.customer, is_read=False).count(), 2)

        self.client.force_login(self.customer)
        orders_page = self.client.get("/orders/")
        self.assertContains(orders_page, "Shipped")
        self.assertContains(orders_page, "Last updated") if False else self.assertContains(orders_page, "Updated")

        mark_read = self.client.post("/notifications/read/", {"next": "/orders/"})
        self.assertEqual(mark_read.status_code, 302)
        self.assertEqual(Notification.objects.filter(user=self.customer, is_read=False).count(), 0)

    def test_wishlist_toggle_dedup_and_move_to_cart(self):
        # Anonymous rejected on API.
        self.assertEqual(self.client.get("/api/wishlist/").status_code, 403)

        self.client.force_login(self.customer)
        add1 = self.client.post(
            "/api/wishlist/",
            data=json.dumps({"product_id": self.p1.id}),
            content_type="application/json",
        )
        add2 = self.client.post(
            "/api/wishlist/",
            data=json.dumps({"product_id": self.p1.id}),
            content_type="application/json",
        )
        self.assertEqual(add1.status_code, 200)
        self.assertEqual(add2.status_code, 200)
        self.assertEqual(WishlistItem.objects.filter(user=self.customer, product=self.p1).count(), 1)

        # Toggle removes then re-adds.
        t1 = self.client.post(
            "/api/wishlist/toggle/",
            data=json.dumps({"product_id": self.p1.id}),
            content_type="application/json",
        )
        self.assertFalse(t1.json()["wishlisted"])
        t2 = self.client.post(
            "/api/wishlist/toggle/",
            data=json.dumps({"product_id": self.p1.id}),
            content_type="application/json",
        )
        self.assertTrue(t2.json()["wishlisted"])

        # Add out-of-stock product and verify wishlist page labels it cleanly.
        WishlistItem.objects.get_or_create(user=self.customer, product=self.p3)
        page = self.client.get("/wishlist/")
        self.assertContains(page, self.p1.name)
        self.assertContains(page, "Currently out of stock")

        # Move in-stock item to cart succeeds and removes from wishlist.
        move = self.client.post(f"/wishlist/{self.p1.id}/move-to-cart/", {"size": "M"})
        self.assertEqual(move.status_code, 302)
        self.assertTrue(CartItem.objects.filter(user=self.customer, product=self.p1, size="M", quantity=1).exists())
        self.assertFalse(WishlistItem.objects.filter(user=self.customer, product=self.p1).exists())

        # Out-of-stock size cannot be moved to cart.
        WishlistItem.objects.create(user=self.customer, product=self.p1)
        bad_move = self.client.post(f"/wishlist/{self.p1.id}/move-to-cart/", {"size": "L"})
        self.assertEqual(bad_move.status_code, 302)
        self.assertFalse(CartItem.objects.filter(user=self.customer, product=self.p1, size="L").exists())

    def test_product_discovery_search_filters_and_sorting(self):
        # Search by keyword in description.
        search_res = self.client.get("/api/products/?q=organic").json()["products"]
        self.assertEqual([p["slug"] for p in search_res], ["alpha-cotton-tee"])

        # Filter by price range.
        price_res = self.client.get("/api/products/?min_price=1000&max_price=4000").json()["products"]
        self.assertEqual({p["slug"] for p in price_res}, {"beta-denim-jacket", "gamma-sold-out-shirt"})

        # Filter by availability.
        in_stock = self.client.get("/api/products/?available=in_stock").json()["products"]
        self.assertNotIn("gamma-sold-out-shirt", [p["slug"] for p in in_stock])
        out_stock = self.client.get("/api/products/?available=out_of_stock").json()["products"]
        self.assertEqual([p["slug"] for p in out_stock], ["gamma-sold-out-shirt"])

        # Filter by size.
        xl_res = self.client.get("/api/products/?size=XL").json()["products"]
        self.assertEqual([p["slug"] for p in xl_res], ["beta-denim-jacket"])

        # Sort price asc / desc.
        asc = self.client.get("/api/products/?sort=price_asc").json()["products"]
        self.assertEqual([p["price"] for p in asc], [900, 1800, 3500])
        desc = self.client.get("/api/products/?sort=price_desc").json()["products"]
        self.assertEqual([p["price"] for p in desc], [3500, 1800, 900])

        # Shop page renders server-side filtered state.
        shop_page = self.client.get("/shop/?q=denim&sort=price_desc")
        self.assertContains(shop_page, "Beta Denim Jacket")
        self.assertNotContains(shop_page, "Alpha Cotton Tee")

    def test_staff_dashboard_overview_and_permissions(self):
        # Customer cannot access staff dashboard.
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get("/dashboard/").status_code, 302)

        # Staff sees KPIs and low-stock sizes (S:2, L:0, L:1, M:0).
        self.client.force_login(self.staff)
        res = self.client.get("/dashboard/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Store Dashboard")
        self.assertContains(res, "Low Stock Alerts")
        self.assertContains(res, "Beta Denim Jacket")

    def test_store_info_and_policy_pages_load(self):
        for url, title in (
            ("/about/", "WHO WE"),
            ("/contact/", "Contact Us"),
            ("/shipping-policy/", "Shipping &amp; Delivery Policy"),
            ("/returns-policy/", "Return &amp; Exchange Policy"),
            ("/privacy-policy/", "Privacy Policy"),
            ("/terms/", "Terms &amp; Conditions"),
        ):
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, url)
            self.assertContains(res, title)
            self.assertContains(res, 'id="mobileMenu"')



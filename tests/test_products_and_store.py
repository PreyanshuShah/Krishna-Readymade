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


class ProductApiTests(TestCase):
    def setUp(self):
        self.staff_user = get_user_model().objects.create_user(
            username="staff",
            password="password",
            is_staff=True,
        )
        self.product = Product.objects.create(
            name="Slim Fit Graphic Tee",
            slug="slim-fit-graphic-tee",
            category="tshirts",
            description="Heavyweight combed cotton tee with modern slim fit.",
            price=1299,
            old_price=1799,
            badge="new",
            icon="T",
            bg="p-bg-1",
            emoji="B",
        )
        sync_product_size_stocks(self.product, default_quantity=10)
        Product.objects.create(
            name="Hidden Shirt",
            slug="hidden-shirt",
            category="shirts",
            price=999,
            is_active=False,
        )

    def test_list_products_returns_active_frontend_payload(self):
        response = self.client.get("/api/products/")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["products"]), 1)
        self.assertEqual(data["products"][0]["name"], "Slim Fit Graphic Tee")
        self.assertEqual(data["products"][0]["cat"], "tshirts")
        self.assertEqual(data["products"][0]["old"], 1799)
        self.assertEqual(data["products"][0]["sizes"], ["XS", "S", "M", "L", "XL", "XXL"])
        self.assertEqual(data["products"][0]["colors"], ["Black", "White", "Navy"])
        self.assertEqual(data["products"][0]["stock_status"], "In stock")

    def test_missing_product_image_returns_default_url(self):
        self.product.image = "products/missing-image.jpeg"
        self.product.save(update_fields=["image"])

        response = self.client.get("/api/products/")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["products"][0]["image_url"], "/media/products/cap2.jpeg")

    def test_product_without_image_returns_default_url(self):
        self.product.image = ""
        self.product.save(update_fields=["image"])

        response = self.client.get("/api/products/")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["products"][0]["image_url"], "/media/products/cap2.jpeg")

    def test_list_products_can_filter_by_category_for_staff_including_inactive(self):
        self.client.force_login(self.staff_user)
        response = self.client.get("/api/products/?category=shirts&all=1")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["products"]), 1)
        self.assertEqual(data["products"][0]["name"], "Hidden Shirt")

    def test_anonymous_cannot_list_inactive_products_with_all_param(self):
        response = self.client.get("/api/products/?all=1")

        self.assertEqual(response.status_code, 200)
        names = [item["name"] for item in response.json()["products"]]
        self.assertIn("Slim Fit Graphic Tee", names)
        self.assertNotIn("Hidden Shirt", names)

    def test_customer_cannot_list_or_fetch_inactive_products(self):
        customer = get_user_model().objects.create_user(
            username="regular_customer",
            password="password",
        )
        hidden = Product.objects.get(slug="hidden-shirt")
        self.client.force_login(customer)

        list_response = self.client.get("/api/products/?all=1")
        detail_response = self.client.get(f"/api/products/{hidden.id}/")

        self.assertEqual(list_response.status_code, 200)
        self.assertNotIn("Hidden Shirt", [item["name"] for item in list_response.json()["products"]])
        self.assertEqual(detail_response.status_code, 404)

    def test_anonymous_cannot_fetch_inactive_product_detail(self):
        hidden = Product.objects.get(slug="hidden-shirt")

        response = self.client.get(f"/api/products/{hidden.id}/")

        self.assertEqual(response.status_code, 404)

    def test_staff_can_fetch_inactive_product_detail(self):
        hidden = Product.objects.get(slug="hidden-shirt")
        self.client.force_login(self.staff_user)

        response = self.client.get(f"/api/products/{hidden.id}/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Hidden Shirt")

    def test_public_can_open_product_detail_page(self):
        response = self.client.get(f"/products/{self.product.slug}/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.product.name)
        self.assertContains(response, "In stock")
        self.assertContains(response, "detailSizeSelector")
        self.assertContains(response, "detailQtyInput")
        self.assertContains(response, "Login to Add to Cart")
        self.assertContains(response, self.product.description)

    def test_authenticated_user_sees_add_to_cart_on_product_detail_page(self):
        self.client.force_login(self.staff_user)

        response = self.client.get(f"/products/{self.product.slug}/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Add to Cart")
        self.assertNotContains(response, "Login to Add to Cart")
        self.assertContains(response, "detailAddBtn")

    def test_mobile_navigation_drawer_renders_on_all_storefront_pages(self):
        for url in ("/", "/collection/", "/shop/", f"/products/{self.product.slug}/", "/new-drop/", "/gallery/", "/about/"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)
            self.assertContains(response, 'id="hamburger"')
            self.assertContains(response, 'id="mobileMenu"')
            self.assertContains(response, "/static/css/layout/mobile.")
            self.assertContains(response, "/static/js/components/navigation.")

    def test_cart_page_renders_quantity_controls(self):
        self.client.force_login(self.staff_user)
        CartItem.objects.create(user=self.staff_user, product=self.product, size="M", quantity=2)

        response = self.client.get("/cart/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-cart-qty-step="-1"')
        self.assertContains(response, 'data-cart-qty-step="1"')
        self.assertContains(response, 'id="mobileMenu"')

    def test_collection_page_contains_active_products_and_category_counts(self):
        response = self.client.get("/collection/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Slim Fit Graphic Tee")
        self.assertContains(response, "1 STYLE")
        self.assertNotContains(response, "Hidden Shirt")

    def test_public_can_open_new_drop_page_with_default_content(self):
        response = self.client.get("/new-drop/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "THE BOLD")
        self.assertContains(response, "SHOP THE DROP")

    def test_new_drop_page_uses_latest_active_admin_content(self):
        NewDrop.objects.create(
            title="ADMIN\nDROP",
            season="Winter Drop 2026",
            season_code="WD 2026",
            description="Added from admin panel.",
            features="Heavy fabric\nLimited stock",
            badge="JUST ADDED",
            visual_number="26",
            icon="D",
            button_text="VIEW PRODUCTS",
        )

        response = self.client.get("/new-drop/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ADMIN")
        self.assertContains(response, "Winter Drop 2026")
        self.assertContains(response, "Heavy fabric")
        self.assertContains(response, "VIEW PRODUCTS")

    def test_home_page_uses_latest_active_new_drop_content(self):
        NewDrop.objects.create(
            title="HOME\nDROP",
            season="Dashain Season 2026",
            season_code="DS 2026",
            description="Shown on the homepage.",
            features="Feature one\nFeature two",
            badge="HOME FEATURE",
            visual_number="26",
            icon="H",
            button_text="SHOP HOME DROP",
        )

        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "HOME")
        self.assertContains(response, "Dashain Season 2026")
        self.assertContains(response, "Feature one")
        self.assertContains(response, "SHOP HOME DROP")

    def test_public_cannot_manage_new_drop_api(self):
        response = self.client.get("/api/new-drop/")

        self.assertEqual(response.status_code, 403)

    def test_staff_can_update_new_drop_from_dashboard_api(self):
        self.client.force_login(self.staff_user)
        response = self.client.post(
            "/api/new-drop/",
            {
                "title": "Dashboard Drop",
                "season": "Festival Season 2026",
                "season_code": "FS 2026",
                "description": "Saved from the custom admin dashboard.",
                "features": "Kurta sets\nShirts\nJeans",
                "badge": "ADMIN ADDED",
                "visual_number": "26",
                "icon": "K",
                "button_text": "SHOP NOW",
                "button_url": "",
                "is_active": "1",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["drop"]["title"], "Dashboard Drop")
        self.assertTrue(NewDrop.objects.filter(title="Dashboard Drop", is_active=True).exists())

        page_response = self.client.get("/new-drop/")

        self.assertEqual(page_response.status_code, 200)
        self.assertContains(page_response, "Dashboard Drop")
        self.assertContains(page_response, "Festival Season 2026")

    def test_create_product(self):
        self.client.force_login(self.staff_user)
        response = self.client.post(
            "/api/products/",
            data=json.dumps(
                {
                    "name": "Urban Cargo Shirt",
                    "cat": "shirts",
                    "price": 1899,
                    "old": 2499,
                    "badge": "trending",
                    "icon": "S",
                    "bg": "p-bg-2",
                    "emoji": "C",
                }
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["slug"], "urban-cargo-shirt")
        self.assertEqual(data["category"], "shirts")
        self.assertEqual(Product.objects.count(), 3)

    def test_patch_product(self):
        self.client.force_login(self.staff_user)
        response = self.client.patch(
            f"/api/products/{self.product.id}/",
            data=json.dumps({"price": 1399, "is_active": False}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.price, 1399)
        self.assertFalse(self.product.is_active)

    def test_put_product_validates_required_fields(self):
        self.client.force_login(self.staff_user)
        response = self.client.put(
            f"/api/products/{self.product.id}/",
            data=json.dumps({"price": 1399}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("name", response.json()["errors"])

    def test_delete_product(self):
        self.client.force_login(self.staff_user)
        response = self.client.delete(f"/api/products/{self.product.id}/")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Product.objects.filter(id=self.product.id).exists())

    def test_public_write_requests_are_rejected(self):
        response = self.client.post(
            "/api/products/",
            data=json.dumps({"name": "Public Product", "price": 100}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)

    def test_public_cannot_access_cart_api(self):
        response = self.client.get("/api/cart/")

        self.assertEqual(response.status_code, 403)

    def test_authenticated_user_cart_is_saved_in_database(self):
        self.client.force_login(self.staff_user)

        add_response = self.client.post(
            "/api/cart/",
            data=json.dumps({"product_id": self.product.id, "size": "M", "quantity": 2}),
            content_type="application/json",
        )
        get_response = self.client.get("/api/cart/")

        self.assertEqual(add_response.status_code, 200)
        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(get_response.json()["items"][0]["name"], self.product.name)
        self.assertEqual(get_response.json()["items"][0]["size"], "M")
        self.assertEqual(get_response.json()["items"][0]["qty"], 2)

    def test_authenticated_user_can_remove_cart_item(self):
        self.client.force_login(self.staff_user)
        self.client.post(
            "/api/cart/",
            data=json.dumps({"product_id": self.product.id, "size": "L", "quantity": 1}),
            content_type="application/json",
        )

        response = self.client.delete(
            "/api/cart/",
            data=json.dumps({"product_id": self.product.id, "size": "L"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["items"], [])

    def test_cart_api_rejects_invalid_product_and_quantity_cleanly(self):
        self.client.force_login(self.staff_user)

        invalid_product_response = self.client.post(
            "/api/cart/",
            data=json.dumps({"product_id": "bad", "size": "M", "quantity": 1}),
            content_type="application/json",
        )
        invalid_quantity_response = self.client.post(
            "/api/cart/",
            data=json.dumps({"product_id": self.product.id, "size": "M", "quantity": 100}),
            content_type="application/json",
        )

        self.assertEqual(invalid_product_response.status_code, 400)
        self.assertIn("product_id", invalid_product_response.json()["errors"])
        self.assertEqual(invalid_quantity_response.status_code, 400)
        self.assertIn("quantity", invalid_quantity_response.json()["errors"])

    def test_cart_page_requires_login(self):
        response = self.client.get("/cart/")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_authenticated_user_can_open_cart_page(self):
        self.client.force_login(self.staff_user)
        CartItem.objects.create(user=self.staff_user, product=self.product, size="M", quantity=2)

        response = self.client.get("/cart/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Shopping Cart")
        self.assertContains(response, self.product.name)
        self.assertContains(response, "NPR 2598")

    def test_admin_products_page_requires_staff_login(self):
        response = self.client.get("/admin-products/")

        self.assertEqual(response.status_code, 302)

    def test_staff_can_open_admin_products_page(self):
        self.client.force_login(self.staff_user)

        response = self.client.get("/admin-products/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Products")

    def test_staff_can_open_admin_product_add_page(self):
        self.client.force_login(self.staff_user)

        response = self.client.get("/dashboard/products/add/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Add Product")

    def test_staff_can_open_admin_product_edit_page(self):
        self.client.force_login(self.staff_user)

        response = self.client.get(f"/dashboard/products/{self.product.id}/edit/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Edit Product")

    def test_admin_product_add_page_requires_staff_login(self):
        response = self.client.get("/dashboard/products/add/")

        self.assertEqual(response.status_code, 302)

    def test_staff_can_open_admin_new_drop_page(self):
        self.client.force_login(self.staff_user)

        response = self.client.get("/dashboard/new-drop/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "New Drop Details")

    def test_admin_new_drop_page_requires_staff_login(self):
        response = self.client.get("/dashboard/new-drop/")

        self.assertEqual(response.status_code, 302)

    def test_public_can_open_login_and_register_pages(self):
        login_response = self.client.get("/login/")
        register_response = self.client.get("/register/")

        self.assertEqual(login_response.status_code, 200)
        self.assertContains(login_response, "Login")
        self.assertEqual(register_response.status_code, 200)
        self.assertContains(register_response, "Register")

    def test_register_creates_and_logs_in_user(self):
        response = self.client.post(
            "/register/?next=/shop/",
            {
                "username": "newcustomer",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/shop/")
        self.assertTrue(get_user_model().objects.filter(username="newcustomer").exists())

    def test_first_registered_user_is_not_promoted_to_admin(self):
        get_user_model().objects.all().delete()

        response = self.client.post(
            "/register/?next=/shop/",
            {
                "username": "firstcustomer",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )

        user = get_user_model().objects.get(username="firstcustomer")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/shop/")

    def test_registered_users_after_first_are_customers(self):
        get_user_model().objects.all().delete()
        get_user_model().objects.create_user(
            username="owner",
            password="password",
            is_staff=True,
            is_superuser=True,
        )

        response = self.client.post(
            "/register/?next=/shop/",
            {
                "username": "customer",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )

        user = get_user_model().objects.get(username="customer")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/shop/")

    def test_ensure_admin_does_not_promote_first_existing_user_without_password(self):
        get_user_model().objects.all().delete()
        first_user = get_user_model().objects.create_user(
            username="firstcustomer",
            password="password",
        )
        get_user_model().objects.create_user(
            username="secondcustomer",
            password="password",
        )

        call_command("ensure_admin", stdout=StringIO())

        first_user.refresh_from_db()
        self.assertFalse(first_user.is_staff)
        self.assertFalse(first_user.is_superuser)
        self.assertFalse(get_user_model().objects.get(username="secondcustomer").is_staff)

    def test_ensure_admin_does_not_promote_customer_when_superuser_exists(self):
        get_user_model().objects.all().delete()
        get_user_model().objects.create_user(
            username="owner",
            password="password",
            is_staff=True,
            is_superuser=True,
        )
        customer = get_user_model().objects.create_user(
            username="customer",
            password="password",
        )

        call_command("ensure_admin", stdout=StringIO())

        customer.refresh_from_db()
        self.assertFalse(customer.is_staff)
        self.assertFalse(customer.is_superuser)

    def test_logout_rejects_get_and_allows_post(self):
        self.client.force_login(self.staff_user)

        get_response = self.client.get("/logout/")
        self.assertEqual(get_response.status_code, 405)
        self.assertTrue(get_response.wsgi_request.user.is_authenticated)

        post_response = self.client.post("/logout/")
        self.assertEqual(post_response.status_code, 302)
        self.assertEqual(post_response["Location"], "/")
        self.assertFalse(post_response.wsgi_request.user.is_authenticated)

    def test_new_drop_api_rejects_unsafe_button_url_schemes(self):
        self.client.force_login(self.staff_user)

        for bad_url in ("javascript:alert(1)", "data:text/html,<script>alert(1)</script>", "//evil.example/phish", "ftp://example.com"):
            response = self.client.post(
                "/api/new-drop/",
                {
                    "title": "Safe Drop",
                    "season": "Season 2026",
                    "season_code": "SS26",
                    "description": "Valid description.",
                    "features": "Feature 1",
                    "badge": "NEW",
                    "visual_number": "26",
                    "icon": "K",
                    "button_text": "SHOP",
                    "button_url": bad_url,
                    "is_active": "1",
                },
            )
            self.assertEqual(response.status_code, 400, f"Expected 400 for {bad_url}")
            self.assertIn("button_url", response.json()["errors"])

    def test_new_drop_view_ignores_unsafe_stored_button_url(self):
        NewDrop.objects.create(
            title="Stored Unsafe",
            season="Season 2026",
            season_code="SS26",
            description="Test",
            features="One",
            badge="TEST",
            visual_number="26",
            icon="K",
            button_text="SHOP",
            button_url="javascript:alert(1)",
            is_active=True,
        )

        response = self.client.get("/new-drop/")

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "javascript:alert(1)")
        self.assertContains(response, 'href="/shop/"')

    def test_image_upload_rejects_svg_and_corrupt_files(self):
        self.client.force_login(self.staff_user)
        svg_file = SimpleUploadedFile(
            "evil.svg",
            b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
            content_type="image/svg+xml",
        )
        fake_png = SimpleUploadedFile(
            "fake.png",
            b"not actually an image",
            content_type="image/png",
        )

        svg_response = self.client.post(
            "/api/products/",
            {"name": "SVG Product", "price": "500", "image": svg_file},
        )
        fake_response = self.client.post(
            "/api/products/",
            {"name": "Fake PNG Product", "price": "500", "image": fake_png},
        )

        self.assertEqual(svg_response.status_code, 400)
        self.assertIn("image", svg_response.json()["errors"])
        self.assertEqual(fake_response.status_code, 400)
        self.assertIn("image", fake_response.json()["errors"])

    def test_image_upload_accepts_valid_png(self):
        self.client.force_login(self.staff_user)
        buf = BytesIO()
        Image.new("RGB", (32, 32), color=(200, 160, 80)).save(buf, format="PNG")
        valid_png = SimpleUploadedFile("valid.png", buf.getvalue(), content_type="image/png")

        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                response = self.client.post(
                    "/api/products/",
                    {"name": "Valid PNG Product", "price": "750", "image": valid_png},
                )
                self.assertEqual(response.status_code, 201)
                self.assertTrue(Product.objects.filter(id=response.json()["id"]).exists())

    def test_product_api_validates_bg_class_and_max_length(self):
        self.client.force_login(self.staff_user)
        response = self.client.post(
            "/api/products/",
            data=json.dumps(
                {
                    "name": "A" * 205,
                    "price": 100,
                    "bg": "p-bg-1 injected-class",
                }
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        errors = response.json()["errors"]
        self.assertIn("name", errors)
        self.assertIn("bg", errors)

    def test_cart_api_rejects_unavailable_size_and_oversized_size(self):
        self.client.force_login(self.staff_user)

        invalid_size = self.client.post(
            "/api/cart/",
            data=json.dumps({"product_id": self.product.id, "size": "INVALID", "quantity": 1}),
            content_type="application/json",
        )
        oversized_size = self.client.post(
            "/api/cart/",
            data=json.dumps({"product_id": self.product.id, "size": "X" * 25, "quantity": 1}),
            content_type="application/json",
        )

        self.assertEqual(invalid_size.status_code, 400)
        self.assertIn("size", invalid_size.json()["errors"])
        self.assertEqual(oversized_size.status_code, 400)
        self.assertIn("size", oversized_size.json()["errors"])

    def test_staff_login_redirects_to_admin_products(self):
        response = self.client.post(
            "/login/?next=/shop/",
            {
                "username": "staff",
                "password": "password",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/admin-products/")

    def test_authenticated_staff_opening_login_redirects_to_admin_products(self):
        self.client.force_login(self.staff_user)

        response = self.client.get("/login/")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/admin-products/")

    def test_profile_page_requires_login(self):
        response = self.client.get("/profile/")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_authenticated_user_can_open_profile_page(self):
        self.client.force_login(self.staff_user)

        response = self.client.get("/profile/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Profile")
        self.assertContains(response, self.staff_user.username)

    def test_missing_page_uses_friendly_error_page(self):
        response = self.client.get("/missing-page/")

        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Page Not Found", status_code=404)


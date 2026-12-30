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

from krishna_backend import urls as project_urls

from .models import CartItem, NewDrop, Notification, Order, OrderItem, Product, ProductStock, WishlistItem
from .services import sync_product_size_stocks, transition_order_status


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
            self.assertContains(response, "/static/css/mobile.")
            self.assertContains(response, "/static/js/mobile-nav.")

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

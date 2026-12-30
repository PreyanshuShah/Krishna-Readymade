from django.conf import settings
from django.db import models

from .media import stored_image_url


class Product(models.Model):
    CATEGORY_CHOICES = [
        ("tshirts", "T-Shirts"),
        ("shirts", "Shirts"),
        ("jeans", "Jeans"),
        ("jackets", "Jackets"),
    ]

    BADGE_CHOICES = [
        ("", "None"),
        ("new", "New"),
        ("trending", "Trending"),
    ]

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="tshirts")
    description = models.TextField(blank=True, default="")
    price = models.PositiveIntegerField(help_text="Price in NPR")
    old_price = models.PositiveIntegerField(help_text="Old price in NPR", blank=True, null=True)
    badge = models.CharField(max_length=20, choices=BADGE_CHOICES, blank=True, default="")
    icon = models.CharField(max_length=10, default="👕", help_text="Emoji/icon for placeholder UI")
    bg = models.CharField(max_length=20, default="p-bg-1", help_text="Background class for card placeholder")
    emoji = models.CharField(max_length=10, default="🖤")
    image = models.ImageField(upload_to="products/", blank=True, null=True)
    sizes = models.CharField(max_length=120, default="XS,S,M,L,XL,XXL", help_text="Comma-separated sizes")
    colors = models.CharField(max_length=160, default="Black,White,Navy", help_text="Comma-separated colors")
    stock_status = models.CharField(max_length=80, default="In stock")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["is_active", "category"], name="idx_product_active_cat"),
            models.Index(fields=["is_active", "-created_at"], name="idx_product_active_created"),
            models.Index(fields=["price"], name="idx_product_price"),
        ]

    def __str__(self):
        return self.name

    def image_url(self):
        return stored_image_url(self.image, fallback="products/cap2.jpeg")

    def size_list(self):
        return [size.strip() for size in self.sizes.split(",") if size.strip()]

    def color_list(self):
        return [color.strip() for color in self.colors.split(",") if color.strip()]

    def size_stock_map(self):
        return {entry.size: entry.quantity for entry in self.size_stocks.all()}

    def total_stock(self):
        return sum(entry.quantity for entry in self.size_stocks.all())


class NewDrop(models.Model):
    title = models.TextField(default="THE BOLD\nCOLLECTION")
    season = models.CharField(max_length=120, default="Summer Season 2025")
    season_code = models.CharField(max_length=40, default="SS 2025")
    description = models.TextField(
        default=(
            "Crafted for those who don't follow trends - they set them. "
            "The Krishna SS25 collection blends streetwear edge with everyday comfort."
        )
    )
    features = models.TextField(
        default=(
            "Premium breathable fabric\n"
            "Limited edition colorways\n"
            "Sizes XS to XXL available\n"
            "Affordable luxury pricing"
        ),
        help_text="Write one feature per line.",
    )
    badge = models.CharField(max_length=80, default="EXCLUSIVE DROP")
    visual_number = models.CharField(max_length=20, default="25")
    icon = models.CharField(max_length=10, default="F", help_text="Short icon or emoji for the visual card")
    button_text = models.CharField(max_length=80, default="SHOP THE DROP")
    button_url = models.CharField(max_length=200, blank=True, default="", help_text="Leave blank to open the shop page")
    image = models.ImageField(upload_to="drops/", blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title.splitlines()[0] if self.title else "New Drop"

    def image_url(self):
        return stored_image_url(self.image, fallback="drops/cap2.jpeg")


class CartItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart_items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    size = models.CharField(max_length=20, default="M")
    quantity = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "product", "size"], name="unique_cart_item_per_user_product_size"),
        ]

    def __str__(self):
        return f"{self.user} - {self.product} ({self.size})"


class ProductStock(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="size_stocks")
    size = models.CharField(max_length=20)
    quantity = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["product_id", "size"]
        constraints = [
            models.UniqueConstraint(fields=["product", "size"], name="unique_stock_per_product_size"),
        ]

    def __str__(self):
        return f"{self.product.name} ({self.size}): {self.quantity}"


class Order(models.Model):
    PROVINCE_CHOICES = [
        ("Koshi", "Koshi Province"),
        ("Madhesh", "Madhesh Province"),
        ("Bagmati", "Bagmati Province"),
        ("Gandaki", "Gandaki Province"),
        ("Lumbini", "Lumbini Province"),
        ("Karnali", "Karnali Province"),
        ("Sudurpashchim", "Sudurpashchim Province"),
    ]

    PAYMENT_METHOD_CHOICES = [
        ("cod", "Cash on Delivery"),
        ("esewa", "eSewa (Coming Soon)"),
        ("khalti", "Khalti (Coming Soon)"),
    ]

    PAYMENT_STATUS_CHOICES = [
        ("pending", "Pending"),
        ("paid", "Paid"),
        ("failed", "Failed"),
        ("refunded", "Refunded"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("processing", "Processing"),
        ("shipped", "Shipped"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    ]

    order_number = models.CharField(max_length=32, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True, default="")
    province = models.CharField(max_length=60, choices=PROVINCE_CHOICES)
    district = models.CharField(max_length=80)
    municipality = models.CharField(max_length=120)
    ward_number = models.PositiveIntegerField()
    street_address = models.CharField(max_length=255)
    notes = models.TextField(blank=True, default="")
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default="cod")
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default="pending")
    subtotal = models.PositiveIntegerField(default=0)
    shipping_fee = models.PositiveIntegerField(default=0)
    total_amount = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    stock_deducted = models.BooleanField(default=False)
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-created_at"], name="idx_order_status_created"),
            models.Index(fields=["user", "-created_at"], name="idx_order_user_created"),
            models.Index(fields=["phone"], name="idx_order_phone"),
        ]

    def __str__(self):
        return f"{self.order_number} - {self.full_name} ({self.get_status_display()})"

    @property
    def item_count(self):
        return sum(item.quantity for item in self.items.all())

    @property
    def formatted_address(self):
        return f"{self.street_address}, Ward {self.ward_number}, {self.municipality}, {self.district}, {self.province} Province"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_items",
    )
    product_name = models.CharField(max_length=200)
    size = models.CharField(max_length=20)
    unit_price = models.PositiveIntegerField(help_text="Unit price in NPR at purchase time")
    quantity = models.PositiveIntegerField()
    line_total = models.PositiveIntegerField()

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.product_name} ({self.size}) x{self.quantity}"


class WishlistItem(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wishlist_items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="wishlisted_by",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "product"], name="unique_wishlist_per_user_product"),
        ]

    def __str__(self):
        return f"{self.user} ♥ {self.product.name}"


class Notification(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
    )
    title = models.CharField(max_length=120)
    message = models.CharField(max_length=255)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_read", "-created_at"], name="idx_notif_user_read_created"),
        ]

    def __str__(self):
        return f"{self.user}: {self.title}"

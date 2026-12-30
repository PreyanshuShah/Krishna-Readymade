from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.utils.html import format_html

from apps.core.validators import validate_safe_url, validate_uploaded_image
from apps.inventory.services import sync_product_size_stocks
from apps.orders.services import transition_order_status

from .models import CartItem, NewDrop, Notification, Order, OrderItem, Product, ProductStock, WishlistItem


class ProductAdminForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = "__all__"

    def clean_image(self):
        return validate_uploaded_image(self.cleaned_data.get("image"))


class NewDropAdminForm(forms.ModelForm):
    class Meta:
        model = NewDrop
        fields = "__all__"

    def clean_image(self):
        return validate_uploaded_image(self.cleaned_data.get("image"))

    def clean_button_url(self):
        return validate_safe_url(self.cleaned_data.get("button_url"), allow_blank=True)


class ProductStockInline(admin.TabularInline):
    model = ProductStock
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    form = ProductAdminForm
    inlines = [ProductStockInline]
    list_display = (
        "image_thumbnail",
        "name",
        "category",
        "price",
        "badge",
        "stock_status",
        "is_active",
        "updated_at",
    )
    list_filter = ("category", "badge", "is_active", "created_at", "updated_at")
    search_fields = ("name", "slug")
    list_editable = ("price", "badge", "is_active")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("-updated_at",)
    readonly_fields = ("image_preview",)
    fields = (
        "name",
        "slug",
        "category",
        "description",
        "price",
        "old_price",
        "badge",
        "icon",
        "bg",
        "emoji",
        "image",
        "image_preview",
        "sizes",
        "colors",
        "stock_status",
        "is_active",
    )

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        sync_product_size_stocks(form.instance)

    @admin.display(description="Image")
    def image_thumbnail(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" alt="{}" style="width: 56px; height: 56px; object-fit: cover; border-radius: 6px;" />',
                obj.image.url,
                obj.name,
            )
        return "-"

    @admin.display(description="Current image")
    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" alt="{}" style="max-width: 280px; max-height: 280px; object-fit: contain;" />',
                obj.image.url,
                obj.name,
            )
        return "No image uploaded"


@admin.register(NewDrop)
class NewDropAdmin(admin.ModelAdmin):
    form = NewDropAdminForm
    list_display = ("title_preview", "season_code", "badge", "is_active", "updated_at")
    list_filter = ("is_active", "created_at", "updated_at")
    search_fields = ("title", "season", "season_code", "badge")
    list_editable = ("is_active",)
    ordering = ("-updated_at",)
    readonly_fields = ("image_preview",)
    fields = (
        "title",
        "season",
        "season_code",
        "description",
        "features",
        "badge",
        "visual_number",
        "icon",
        "button_text",
        "button_url",
        "image",
        "image_preview",
        "is_active",
    )

    @admin.display(description="Title")
    def title_preview(self, obj):
        return obj.title.splitlines()[0] if obj.title else "-"

    @admin.display(description="Current image")
    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" alt="{}" style="max-width: 320px; max-height: 320px; object-fit: contain;" />',
                obj.image.url,
                obj.title.splitlines()[0] if obj.title else "New Drop",
            )
        return "No image uploaded"


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "size", "quantity", "updated_at")
    list_filter = ("size", "created_at", "updated_at")
    search_fields = ("user__username", "product__name")
    ordering = ("-updated_at",)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product", "product_name", "size", "unit_price", "quantity", "line_total")
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    inlines = [OrderItemInline]
    list_display = (
        "order_number",
        "full_name",
        "phone",
        "province",
        "payment_method",
        "total_amount",
        "status",
        "stock_deducted",
        "created_at",
    )
    list_filter = ("status", "payment_method", "payment_status", "province", "created_at")
    search_fields = ("order_number", "full_name", "phone", "email")
    readonly_fields = (
        "order_number",
        "user",
        "subtotal",
        "shipping_fee",
        "total_amount",
        "stock_deducted",
        "idempotency_key",
        "created_at",
        "updated_at",
    )
    ordering = ("-created_at",)

    def save_model(self, request, obj, form, change):
        if change and "status" in form.changed_data:
            new_status = obj.status
            obj.status = form.initial.get("status", obj.status)
            super().save_model(request, obj, form, change)
            try:
                transition_order_status(obj, new_status)
            except ValidationError as exc:
                messages.error(request, exc.messages[0])
            return
        super().save_model(request, obj, form, change)


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "created_at")
    search_fields = ("user__username", "product__name")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "order", "title", "is_read", "created_at")
    list_filter = ("is_read", "created_at")
    search_fields = ("user__username", "title", "message")

import json
import uuid

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.models import CustomerProfile

from .api import filter_products_queryset, product_payload, products_payload
from .forms import CheckoutForm, OrderStatusForm
from .media import stored_image_url
from .models import CartItem, NewDrop, Notification, Order, Product, ProductStock, WishlistItem
from .services import (
    ORDER_STATUS_STEPS,
    available_stock_for,
    calculate_shipping_fee,
    create_order_from_cart,
    transition_order_status,
)
from .validators import is_safe_url


def new_drop_context():
    active_drop = NewDrop.objects.filter(is_active=True).first()
    shop_url = reverse("shop")

    if active_drop:
        return {
            "title": active_drop.title,
            "season": active_drop.season,
            "season_code": active_drop.season_code,
            "description": active_drop.description,
            "features": [feature.strip() for feature in active_drop.features.splitlines() if feature.strip()],
            "badge": active_drop.badge,
            "visual_number": active_drop.visual_number,
            "icon": active_drop.icon,
            "button_text": active_drop.button_text,
            "button_url": active_drop.button_url if active_drop.button_url and is_safe_url(active_drop.button_url) else shop_url,
            "image_url": stored_image_url(active_drop.image, fallback="drops/cap2.jpeg"),
        }

    return {
        "title": "THE BOLD\nCOLLECTION",
        "season": "Summer Season 2025",
        "season_code": "SS 2025",
        "description": (
            "Crafted for those who don't follow trends - they set them. "
            "The Krishna SS25 collection blends streetwear edge with everyday comfort."
        ),
        "features": [
            "Premium breathable fabric",
            "Limited edition colorways",
            "Sizes XS to XXL available",
            "Affordable luxury pricing",
        ],
        "badge": "EXCLUSIVE DROP",
        "visual_number": "25",
        "icon": "F",
        "button_text": "SHOP THE DROP",
        "button_url": shop_url,
        "image_url": stored_image_url(None, fallback="drops/cap2.jpeg"),
    }


def _category_cards():
    category_icons = {
        "shirts": "👔",
        "tshirts": "👕",
        "jeans": "👖",
        "jackets": "🧥",
    }
    category_backgrounds = {
        "shirts": "cat-bg-1",
        "tshirts": "cat-bg-2",
        "jeans": "cat-bg-3",
        "jackets": "cat-bg-4",
    }
    counts_by_category = dict(
        Product.objects.filter(is_active=True)
        .values("category")
        .annotate(total=Count("id"))
        .values_list("category", "total")
    )
    return [
        {
            "value": value,
            "label": label.upper(),
            "icon": category_icons.get(value, "K"),
            "background": category_backgrounds.get(value, "cat-bg-1"),
            "count": counts_by_category.get(value, 0),
        }
        for value, label in Product.CATEGORY_CHOICES
    ]


def home(request):
    wishlist_ids = (
        list(WishlistItem.objects.filter(user=request.user).values_list("product_id", flat=True))
        if request.user.is_authenticated
        else []
    )
    context = {
        "products_json": json.dumps(products_payload(), cls=DjangoJSONEncoder),
        "wishlist_ids_json": json.dumps(wishlist_ids),
        "categories": _category_cards(),
        "drop": new_drop_context(),
    }
    return render(request, "index.html", context)


def collection(request):
    context = {
        "categories": _category_cards(),
        "products_json": json.dumps(products_payload(), cls=DjangoJSONEncoder),
        "selected_category": request.GET.get("category", ""),
    }
    return render(request, "collection.html", context)


def shop(request):
    filtered_products = filter_products_queryset(request)
    payloads = [product_payload(product) for product in filtered_products]
    wishlist_ids = (
        list(WishlistItem.objects.filter(user=request.user).values_list("product_id", flat=True))
        if request.user.is_authenticated
        else []
    )
    all_sizes = ["XS", "S", "M", "L", "XL", "XXL"]
    context = {
        "products_json": json.dumps(payloads, cls=DjangoJSONEncoder),
        "wishlist_ids_json": json.dumps(wishlist_ids),
        "result_count": len(payloads),
        "category_choices": Product.CATEGORY_CHOICES,
        "size_choices": all_sizes,
        "selected_category": (request.GET.get("category") or request.GET.get("cat") or "all").strip().lower(),
        "selected_size": (request.GET.get("size") or "").strip().upper(),
        "selected_available": (request.GET.get("available") or "all").strip().lower(),
        "selected_sort": (request.GET.get("sort") or "newest").strip().lower(),
        "search_query": (request.GET.get("q") or "").strip(),
        "min_price": (request.GET.get("min_price") or "").strip(),
        "max_price": (request.GET.get("max_price") or "").strip(),
    }
    return render(request, "shop.html", context)


def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    sizes = product.size_list()
    colors = product.color_list()
    stock_map = product.size_stock_map()
    size_options = [
        {
            "size": size,
            "stock": stock_map.get(size, 0),
        }
        for size in sizes
    ]
    total_stock = sum(option["stock"] for option in size_options)
    first_available = next((option["size"] for option in size_options if option["stock"] > 0), sizes[0] if sizes else "")
    context = {
        "product": product,
        "sizes": sizes,
        "colors": colors,
        "size_options": size_options,
        "total_stock": total_stock,
        "first_available_size": first_available,
    }
    return render(request, "product-detail.html", context)


def _cart_summary_context(user):
    cart_items = (
        CartItem.objects.select_related("product")
        .filter(user=user)
        .order_by("created_at")
    )
    items = []
    has_stock_issue = False
    for item in cart_items:
        is_active = item.product.is_active
        available = available_stock_for(item.product, item.size) if is_active else 0
        stock_error = ""
        if not is_active:
            stock_error = "No longer available"
            has_stock_issue = True
        elif available < 1:
            stock_error = "Out of stock"
            has_stock_issue = True
        elif item.quantity > available:
            stock_error = f"Only {available} left in stock"
            has_stock_issue = True

        items.append(
            {
                "id": item.id,
                "product": item.product,
                "size": item.size,
                "quantity": item.quantity,
                "unit_price": item.product.price,
                "line_total": item.quantity * item.product.price,
                "available_stock": available,
                "stock_error": stock_error,
                "is_active": is_active,
            }
        )

    subtotal = sum(item["line_total"] for item in items if item["is_active"])
    shipping_fee = calculate_shipping_fee(subtotal) if items else 0
    total = subtotal + shipping_fee
    item_count = sum(item["quantity"] for item in items if item["is_active"])
    order_lines = [
        "Hello Krishna Readymade, I want to place an order:",
        "",
        *[
            f"{index}. {item['product'].name} (Size: {item['size']}) x{item['quantity']} - NPR {item['line_total']:,}"
            for index, item in enumerate(items, start=1)
            if item["is_active"]
        ],
        "",
        f"Total: NPR {total:,}",
        "",
        "Please confirm availability and payment details.",
    ]
    return {
        "items": items,
        "item_count": item_count,
        "subtotal": subtotal,
        "shipping_fee": shipping_fee,
        "total": total,
        "has_stock_issue": has_stock_issue,
        "order_message": "\n".join(order_lines),
    }


@login_required
def cart(request):
    return render(request, "cart.html", _cart_summary_context(request.user))


@login_required
def checkout(request):
    cart_ctx = _cart_summary_context(request.user)
    if not cart_ctx["items"]:
        messages.info(request, "Your cart is empty. Add products before checking out.")
        return redirect("shop")

    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if form.is_valid():
            try:
                order, created = create_order_from_cart(request.user, form.cleaned_data)
            except ValidationError as exc:
                form.add_error(None, exc.messages[0])
            else:
                if created:
                    messages.success(request, f"Order {order.order_number} placed successfully!")
                return redirect("order_confirmation", order_number=order.order_number)
    else:
        profile, _created = CustomerProfile.objects.get_or_create(user=request.user)
        full_name = f"{request.user.first_name} {request.user.last_name}".strip()
        form = CheckoutForm(
            initial={
                "full_name": full_name,
                "phone": profile.phone,
                "email": request.user.email or "",
                "province": profile.province,
                "district": profile.district,
                "municipality": profile.municipality,
                "ward_number": profile.ward_number or "",
                "street_address": profile.street_address,
                "payment_method": "cod",
                "idempotency_key": uuid.uuid4().hex,
            }
        )

    context = {
        **cart_ctx,
        "form": form,
    }
    return render(request, "checkout.html", context)


def _get_authorized_order(request, order_number):
    if request.user.is_staff:
        return get_object_or_404(Order.objects.prefetch_related("items"), order_number=order_number)
    return get_object_or_404(
        Order.objects.prefetch_related("items"),
        order_number=order_number,
        user=request.user,
    )


@login_required
def order_confirmation(request, order_number):
    order = _get_authorized_order(request, order_number)
    return render(request, "order-confirmation.html", {"order": order})


@login_required
def my_orders(request):
    orders = Order.objects.filter(user=request.user).prefetch_related("items")
    notifications = Notification.objects.filter(user=request.user)[:8]
    unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
    return render(
        request,
        "orders.html",
        {
            "orders": orders,
            "notifications": notifications,
            "unread_count": unread_count,
        },
    )


@login_required
@require_POST
def mark_notifications_read(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    messages.success(request, "Notifications marked as read.")
    next_url = request.POST.get("next") or ""
    if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return redirect(next_url)
    return redirect("profile")


@login_required
def wishlist(request):
    entries = (
        WishlistItem.objects.select_related("product")
        .prefetch_related("product__size_stocks")
        .filter(user=request.user)
        .order_by("-created_at")
    )
    items = []
    for entry in entries:
        product = entry.product
        stock_map = product.size_stock_map()
        size_options = [
            {"size": size, "stock": stock_map.get(size, 0)}
            for size in product.size_list()
        ]
        total_stock = sum(opt["stock"] for opt in size_options)
        first_available = next((opt["size"] for opt in size_options if opt["stock"] > 0), "")
        items.append(
            {
                "id": entry.id,
                "product": product,
                "size_options": size_options,
                "first_available": first_available,
                "total_stock": total_stock,
                "is_available": product.is_active and total_stock > 0,
            }
        )
    return render(request, "wishlist.html", {"items": items})


@login_required
@require_POST
def wishlist_move_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if not product.is_active:
        messages.error(request, f"{product.name} is no longer available.")
        return redirect("wishlist")

    requested_size = (request.POST.get("size") or "").strip()
    allowed_sizes = {s.upper(): s for s in product.size_list()}
    if not requested_size or requested_size.upper() not in allowed_sizes:
        messages.error(request, "Select an available size before moving to cart.")
        return redirect("wishlist")
    size = allowed_sizes[requested_size.upper()]

    available = available_stock_for(product, size)
    if available < 1:
        messages.error(request, f"{product.name} (Size {size}) is currently out of stock.")
        return redirect("wishlist")

    cart_item, created = CartItem.objects.get_or_create(
        user=request.user,
        product=product,
        size=size,
        defaults={"quantity": 1},
    )
    if not created:
        if cart_item.quantity + 1 > available:
            messages.error(
                request,
                f"Only {available} available for {product.name} (Size {size}). Your cart already has {cart_item.quantity}.",
            )
            return redirect("wishlist")
        cart_item.quantity += 1
        cart_item.save(update_fields=["quantity", "updated_at"])

    WishlistItem.objects.filter(user=request.user, product=product).delete()
    messages.success(request, f"Moved {product.name} (Size {size}) to your cart.")
    return redirect("wishlist")


@login_required
@require_POST
def wishlist_remove(request, product_id):
    WishlistItem.objects.filter(user=request.user, product_id=product_id).delete()
    messages.info(request, "Removed item from your wishlist.")
    return redirect("wishlist")


def contact(request):
    return render(
        request,
        "info-page.html",
        {
            "page_label": "Get In Touch",
            "page_title": "Contact Us",
            "page_subtitle": "Reach Krishna Readymade for product questions, sizing help, or order support.",
            "sections": [
                {
                    "heading": "Direct Contact",
                    "body": [
                        "Phone: 9842169807 / 9765381026",
                        "WhatsApp: wa.me/9779842169807",
                        "Instagram: @kris_hnareadymade",
                    ],
                },
                {
                    "heading": "Store Location & Hours",
                    "body": [
                        "[Owner confirmation required: insert exact physical store street address, city, and landmark.]",
                        "[Owner confirmation required: insert store opening days and hours.]",
                        "[Owner confirmation required: insert official business support email address.]",
                    ],
                },
            ],
        },
    )


def shipping_policy(request):
    return render(
        request,
        "info-page.html",
        {
            "page_label": "Store Policy",
            "page_title": "Shipping & Delivery Policy",
            "page_subtitle": "How Krishna Readymade processes and delivers orders across Nepal.",
            "sections": [
                {
                    "heading": "Delivery Areas & Fees",
                    "body": [
                        "We accept delivery addresses across all 7 provinces of Nepal.",
                        "[Owner confirmation required: confirm whether delivery is free nationwide or specify exact fees inside/outside valley.]",
                    ],
                },
                {
                    "heading": "Estimated Delivery Times",
                    "body": [
                        "Orders are verified and prepared once received.",
                        "[Owner confirmation required: insert standard delivery timeframes (e.g., inside valley vs outside valley).]",
                    ],
                },
                {
                    "heading": "Payment on Delivery",
                    "body": [
                        "Currently, Cash on Delivery (COD) is the only active payment method. Please keep the exact order total ready at delivery.",
                    ],
                },
            ],
        },
    )


def returns_policy(request):
    return render(
        request,
        "info-page.html",
        {
            "page_label": "Store Policy",
            "page_title": "Return & Exchange Policy",
            "page_subtitle": "Guidelines for requesting size exchanges or returns.",
            "sections": [
                {
                    "heading": "Eligibility Window",
                    "body": [
                        "[Owner confirmation required: specify number of days allowed for returns or size exchanges after delivery.]",
                        "Items generally must be unworn, unwashed, and with original tags intact. [Owner confirmation required: confirm exact conditions.]",
                    ],
                },
                {
                    "heading": "How to Request an Exchange",
                    "body": [
                        "Contact us on WhatsApp (9842169807) or Instagram (@kris_hnareadymade) with your order number (e.g., KR-YYYYMMDD-XXXXXX).",
                        "[Owner confirmation required: clarify who covers return shipping costs for size exchanges vs defective items.]",
                    ],
                },
            ],
        },
    )


def privacy_policy(request):
    return render(
        request,
        "info-page.html",
        {
            "page_label": "Legal",
            "page_title": "Privacy Policy",
            "page_subtitle": "How customer details are collected and used on Krishna Readymade.",
            "sections": [
                {
                    "heading": "Information We Collect",
                    "body": [
                        "When you create an account or place an order, we store your username, optional name/email, Nepal phone number, delivery address, cart items, wishlist items, and order history.",
                    ],
                },
                {
                    "heading": "How We Use Information",
                    "body": [
                        "Your details are used strictly to process orders, arrange delivery, provide on-site order status updates, and respond to support requests.",
                        "[Owner confirmation required: specify data retention period and any third-party delivery couriers receiving customer addresses.]",
                    ],
                },
                {
                    "heading": "Your Controls",
                    "body": [
                        "You can update your profile and saved delivery address anytime from your account page. To request account or data deletion, contact us directly.",
                    ],
                },
            ],
        },
    )


def terms(request):
    return render(
        request,
        "info-page.html",
        {
            "page_label": "Legal",
            "page_title": "Terms & Conditions",
            "page_subtitle": "Terms governing orders and use of the Krishna Readymade website.",
            "sections": [
                {
                    "heading": "Orders & Pricing",
                    "body": [
                        "All prices are listed in NPR and verified on our server when an order is placed.",
                        "Placing a Cash on Delivery order reserves stock subject to availability and final confirmation.",
                    ],
                },
                {
                    "heading": "Cancellations & Changes",
                    "body": [
                        "[Owner confirmation required: specify when customers may cancel or modify an order before dispatch.]",
                        "If an order is cancelled by staff before fulfillment, reserved size stock is automatically restored.",
                    ],
                },
                {
                    "heading": "Updates & Governing Law",
                    "body": [
                        "[Owner confirmation required: insert registered business name, jurisdiction details, and effective date.]",
                    ],
                },
            ],
        },
    )


@login_required
def order_detail(request, order_number):
    order = _get_authorized_order(request, order_number)
    current_step_index = (
        ORDER_STATUS_STEPS.index(order.status) if order.status in ORDER_STATUS_STEPS else -1
    )
    status_steps = [
        {
            "code": code,
            "label": code.capitalize(),
            "completed": current_step_index >= idx,
            "current": current_step_index == idx,
        }
        for idx, code in enumerate(ORDER_STATUS_STEPS)
    ]
    return render(
        request,
        "order-detail.html",
        {
            "order": order,
            "status_steps": status_steps,
        },
    )


def new_drop(request):
    return render(request, "new-drop.html", {"drop": new_drop_context()})


def gallery(request):
    return render(request, "gallery.html")


def about(request):
    return render(request, "about.html")


@staff_member_required
def admin_dashboard(request):
    all_orders = Order.objects.all()
    revenue = (
        all_orders.exclude(status="cancelled").aggregate(total=Sum("total_amount"))["total"]
        or 0
    )
    low_stocks = (
        ProductStock.objects.select_related("product")
        .filter(product__is_active=True, quantity__lte=3)
        .order_by("quantity", "product__name")[:12]
    )
    context = {
        "active_admin_page": "overview",
        "counts": {
            "total_orders": all_orders.count(),
            "pending_orders": all_orders.filter(status="pending").count(),
            "active_orders": all_orders.filter(status__in=["confirmed", "processing", "shipped"]).count(),
            "delivered_orders": all_orders.filter(status="delivered").count(),
            "cancelled_orders": all_orders.filter(status="cancelled").count(),
            "total_products": Product.objects.count(),
            "active_products": Product.objects.filter(is_active=True).count(),
            "low_stock_count": ProductStock.objects.filter(product__is_active=True, quantity__lte=3).count(),
            "revenue": revenue,
        },
        "recent_orders": all_orders.prefetch_related("items")[:8],
        "low_stocks": low_stocks,
    }
    return render(request, "admin/dashboard.html", context)


@staff_member_required
def admin_products(request):
    context = {
        "active_admin_page": "products",
        "category_choices": Product.CATEGORY_CHOICES,
        "badge_choices": Product.BADGE_CHOICES,
    }
    return render(request, "admin/products.html", context)


@staff_member_required
def admin_product_add(request):
    context = {
        "active_admin_page": "products",
        "form_title": "Add Product",
        "product_id": "",
        "category_choices": Product.CATEGORY_CHOICES,
        "badge_choices": Product.BADGE_CHOICES,
    }
    return render(request, "admin/product-form.html", context)


@staff_member_required
def admin_product_edit(request, product_id):
    get_object_or_404(Product, id=product_id)
    context = {
        "active_admin_page": "products",
        "form_title": "Edit Product",
        "product_id": product_id,
        "category_choices": Product.CATEGORY_CHOICES,
        "badge_choices": Product.BADGE_CHOICES,
    }
    return render(request, "admin/product-form.html", context)


@staff_member_required
def admin_new_drop(request):
    return render(request, "admin/new-drop.html", {"active_admin_page": "new_drop"})


@staff_member_required
def admin_orders(request):
    orders_qs = Order.objects.prefetch_related("items").order_by("-created_at")
    query = (request.GET.get("q") or "").strip()
    status_filter = (request.GET.get("status") or "").strip()

    if query:
        orders_qs = orders_qs.filter(
            Q(order_number__icontains=query)
            | Q(full_name__icontains=query)
            | Q(phone__icontains=query)
            | Q(email__icontains=query)
        )
    if status_filter and status_filter != "all":
        orders_qs = orders_qs.filter(status=status_filter)

    all_orders = Order.objects.all()
    counts = {
        "total": all_orders.count(),
        "pending": all_orders.filter(status="pending").count(),
        "active": all_orders.filter(status__in=["confirmed", "processing", "shipped"]).count(),
        "delivered": all_orders.filter(status="delivered").count(),
        "cancelled": all_orders.filter(status="cancelled").count(),
    }

    context = {
        "active_admin_page": "orders",
        "orders": orders_qs,
        "counts": counts,
        "status_choices": Order.STATUS_CHOICES,
        "status_filter": status_filter or "all",
        "search_query": query,
    }
    return render(request, "admin/orders.html", context)


@staff_member_required
def admin_order_detail(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related("items__product"), order_number=order_number)
    if request.method == "POST":
        form = OrderStatusForm(request.POST)
        if form.is_valid():
            new_status = form.cleaned_data["status"]
            try:
                order = transition_order_status(order, new_status)
            except ValidationError as exc:
                messages.error(request, exc.messages[0])
            else:
                messages.success(request, f"Order status updated to {order.get_status_display()}.")
                return redirect("admin_order_detail", order_number=order.order_number)
    else:
        form = OrderStatusForm(initial={"status": order.status})

    context = {
        "active_admin_page": "orders",
        "order": order,
        "form": form,
        "status_choices": Order.STATUS_CHOICES,
    }
    return render(request, "admin/order-detail.html", context)

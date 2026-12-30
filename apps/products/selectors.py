from django.db.models import Q, Sum
from django.db.models.functions import Coalesce

from apps.core.media import stored_image_url
from apps.dashboard.permissions import is_staff_user
from apps.store.models import Product


def product_payload(product):
    old_price = product.old_price or product.price
    size_stocks = product.size_stock_map()
    return {
        "id": product.id,
        "name": product.name,
        "slug": product.slug,
        "description": product.description,
        "price": product.price,
        "old": old_price,
        "old_price": old_price,
        "cat": product.category,
        "category": product.category,
        "badge": product.badge,
        "icon": product.icon,
        "bg": product.bg,
        "emoji": product.emoji,
        "image_url": stored_image_url(product.image, fallback="products/cap2.jpeg"),
        "sizes": product.size_list(),
        "colors": product.color_list(),
        "size_stocks": size_stocks,
        "total_stock": sum(size_stocks.values()),
        "stock_status": product.stock_status,
        "is_active": product.is_active,
        "created_at": product.created_at,
        "updated_at": product.updated_at,
    }


def new_drop_payload(drop):
    return {
        "id": drop.id,
        "title": drop.title,
        "season": drop.season,
        "season_code": drop.season_code,
        "description": drop.description,
        "features": drop.features,
        "badge": drop.badge,
        "visual_number": drop.visual_number,
        "icon": drop.icon,
        "button_text": drop.button_text,
        "button_url": drop.button_url,
        "image_url": stored_image_url(drop.image, fallback="drops/cap2.jpeg"),
        "is_active": drop.is_active,
        "created_at": drop.created_at,
        "updated_at": drop.updated_at,
    }


def products_payload(include_inactive=False):
    products = Product.objects.prefetch_related("size_stocks").order_by("id")
    if not include_inactive:
        products = products.filter(is_active=True)
    return [product_payload(product) for product in products]


def filter_products_queryset(request):
    products = Product.objects.prefetch_related("size_stocks").annotate(
        total_stock_qty=Coalesce(Sum("size_stocks__quantity"), 0)
    )
    requested_all = request.GET.get("all") in {"1", "true", "yes"}
    include_inactive = requested_all and is_staff_user(request)

    if not include_inactive:
        products = products.filter(is_active=True)

    category = (request.GET.get("category") or request.GET.get("cat") or "").strip().lower()
    if category and category != "all":
        products = products.filter(category=category)

    badge = request.GET.get("badge")
    if badge is not None and badge != "all":
        products = products.filter(badge=badge)

    query = (request.GET.get("q") or "").strip()
    if query:
        products = products.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(category__icontains=query)
        )

    min_price = (request.GET.get("min_price") or "").strip()
    if min_price:
        try:
            products = products.filter(price__gte=max(0, int(min_price)))
        except ValueError:
            pass

    max_price = (request.GET.get("max_price") or "").strip()
    if max_price:
        try:
            products = products.filter(price__lte=max(0, int(max_price)))
        except ValueError:
            pass

    available = (request.GET.get("available") or "").strip().lower()
    if available in {"in_stock", "1", "true"}:
        products = products.filter(total_stock_qty__gt=0)
    elif available in {"out_of_stock", "0", "false"}:
        products = products.filter(total_stock_qty=0)

    size_filter = (request.GET.get("size") or "").strip().upper()
    if size_filter and size_filter != "ALL":
        matching_ids = [
            product.id
            for product in products
            if size_filter in {s.upper() for s in product.size_list()}
        ]
        products = products.filter(id__in=matching_ids)

    sort = (request.GET.get("sort") or "").strip().lower()
    if sort == "price_asc":
        products = products.order_by("price", "id")
    elif sort == "price_desc":
        products = products.order_by("-price", "id")
    elif sort == "newest":
        products = products.order_by("-created_at", "-id")
    else:
        products = products.order_by("-created_at", "id")

    return products

import json

from django.core.serializers.json import DjangoJSONEncoder
from django.shortcuts import get_object_or_404, render

from apps.store.models import Product
from apps.wishlist.selectors import get_wishlist_ids

from .selectors import filter_products_queryset, product_payload


def shop(request):
    filtered_products = filter_products_queryset(request)
    payloads = [product_payload(product) for product in filtered_products]
    context = {
        "products_json": json.dumps(payloads, cls=DjangoJSONEncoder),
        "wishlist_ids_json": json.dumps(get_wishlist_ids(request.user)),
        "result_count": len(payloads),
        "category_choices": Product.CATEGORY_CHOICES,
        "size_choices": ["XS", "S", "M", "L", "XL", "XXL"],
        "selected_category": (request.GET.get("category") or request.GET.get("cat") or "all").strip().lower(),
        "selected_size": (request.GET.get("size") or "").strip().upper(),
        "selected_available": (request.GET.get("available") or "all").strip().lower(),
        "selected_sort": (request.GET.get("sort") or "newest").strip().lower(),
        "search_query": (request.GET.get("q") or "").strip(),
        "min_price": (request.GET.get("min_price") or "").strip(),
        "max_price": (request.GET.get("max_price") or "").strip(),
    }
    return render(request, "products/shop.html", context)


def product_detail(request, slug):
    product = get_object_or_404(Product.objects.prefetch_related("size_stocks"), slug=slug, is_active=True)
    sizes = product.size_list()
    colors = product.color_list()
    stock_map = product.size_stock_map()
    size_options = [
        {"size": size, "stock": stock_map.get(size, 0)}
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
    return render(request, "products/product_detail.html", context)

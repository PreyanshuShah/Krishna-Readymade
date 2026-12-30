from apps.products.selectors import product_payload
from apps.store.models import WishlistItem


def get_wishlist_ids(user):
    if not user or not user.is_authenticated:
        return []
    return list(WishlistItem.objects.filter(user=user).values_list("product_id", flat=True))


def wishlist_payload(user):
    items = (
        WishlistItem.objects.select_related("product")
        .prefetch_related("product__size_stocks")
        .filter(user=user)
        .order_by("-created_at")
    )
    return {
        "items": [
            {
                "id": item.id,
                "product": product_payload(item.product),
                "is_available": item.product.is_active and item.product.total_stock() > 0,
            }
            for item in items
        ],
        "product_ids": [item.product_id for item in items],
    }

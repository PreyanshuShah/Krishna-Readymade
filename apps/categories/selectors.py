from django.db.models import Count

from apps.store.models import Product

CATEGORY_ICONS = {
    "shirts": "👔",
    "tshirts": "👕",
    "jeans": "👖",
    "jackets": "🧥",
}

CATEGORY_BACKGROUNDS = {
    "shirts": "cat-bg-1",
    "tshirts": "cat-bg-2",
    "jeans": "cat-bg-3",
    "jackets": "cat-bg-4",
}


def get_category_cards():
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
            "icon": CATEGORY_ICONS.get(value, "K"),
            "background": CATEGORY_BACKGROUNDS.get(value, "cat-bg-1"),
            "count": counts_by_category.get(value, 0),
        }
        for value, label in Product.CATEGORY_CHOICES
    ]

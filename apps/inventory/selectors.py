from apps.store.models import ProductStock


def available_stock_for(product, size):
    stock = ProductStock.objects.filter(product=product, size=size).first()
    if stock is None:
        return 0
    return stock.quantity


def get_low_stock_variants(threshold=3, limit=12):
    return (
        ProductStock.objects.select_related("product")
        .filter(product__is_active=True, quantity__lte=threshold)
        .order_by("quantity", "product__name")[:limit]
    )


def count_low_stock_variants(threshold=3):
    return ProductStock.objects.filter(product__is_active=True, quantity__lte=threshold).count()

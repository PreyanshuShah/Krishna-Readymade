from django.core.exceptions import ValidationError
from django.db.models import F
from django.utils import timezone

from apps.store.models import ProductStock


def sync_product_size_stocks(product, default_quantity=None, size_stock_map=None):
    """Ensure every configured product size has a ProductStock record."""
    if default_quantity is None:
        default_quantity = 0 if "out" in (product.stock_status or "").lower() else 10

    sizes = product.size_list()
    for size in sizes:
        override_qty = None
        if isinstance(size_stock_map, dict) and size in size_stock_map:
            override_qty = max(0, int(size_stock_map[size]))

        stock, created = ProductStock.objects.get_or_create(
            product=product,
            size=size,
            defaults={"quantity": default_quantity if override_qty is None else override_qty},
        )
        if not created and override_qty is not None and stock.quantity != override_qty:
            stock.quantity = override_qty
            stock.save(update_fields=["quantity", "updated_at"])

    return ProductStock.objects.filter(product=product).order_by("size")


def lock_stocks_for_items(pairs):
    """Lock ProductStock rows in deterministic order to avoid deadlocks."""
    product_ids = sorted({product_id for product_id, _size in pairs})
    stocks = list(
        ProductStock.objects.select_for_update()
        .filter(product_id__in=product_ids)
        .order_by("id")
    )
    return {(stock.product_id, stock.size): stock for stock in stocks}


def deduct_stock_items(items, stock_map):
    for item in items:
        key = (item["product"].id, item["size"])
        stock = stock_map.get(key)
        if stock is None or stock.quantity < item["quantity"]:
            available = stock.quantity if stock else 0
            raise ValidationError(
                f"Insufficient stock for {item['product'].name} (Size {item['size']}). "
                f"Available: {available}, requested: {item['quantity']}."
            )

    for item in items:
        key = (item["product"].id, item["size"])
        ProductStock.objects.filter(id=stock_map[key].id).update(
            quantity=F("quantity") - item["quantity"],
            updated_at=timezone.now(),
        )


def restore_stock_for_order(order):
    order_items = list(order.items.select_related("product"))
    pairs = [(item.product_id, item.size) for item in order_items if item.product_id]
    if not pairs:
        return
    stock_map = lock_stocks_for_items(pairs)
    for item in order_items:
        if not item.product_id:
            continue
        stock = stock_map.get((item.product_id, item.size))
        if stock is None:
            ProductStock.objects.create(
                product_id=item.product_id,
                size=item.size,
                quantity=item.quantity,
            )
        else:
            ProductStock.objects.filter(id=stock.id).update(
                quantity=F("quantity") + item.quantity,
                updated_at=timezone.now(),
            )

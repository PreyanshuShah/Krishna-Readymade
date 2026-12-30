from apps.inventory.selectors import available_stock_for
from apps.orders.services import calculate_shipping_fee
from apps.products.selectors import product_payload
from apps.store.models import CartItem


def frontend_cart_product_payload(product):
    payload = product_payload(product)
    return {
        "id": payload["id"],
        "name": payload["name"],
        "slug": payload["slug"],
        "price": payload["price"],
        "old": payload["old"],
        "cat": payload["cat"],
        "badge": payload["badge"],
        "icon": payload["icon"],
        "bg": payload["bg"],
        "emoji": payload["emoji"],
        "imageUrl": payload["image_url"],
        "sizes": payload["sizes"],
        "colors": payload["colors"],
        "stockStatus": payload["stock_status"],
    }


def cart_item_payload(cart_item):
    return {
        **frontend_cart_product_payload(cart_item.product),
        "size": cart_item.size,
        "qty": cart_item.quantity,
    }


def cart_payload(user):
    items = (
        CartItem.objects.select_related("product")
        .filter(user=user, product__is_active=True)
        .order_by("created_at")
    )
    return {"items": [cart_item_payload(item) for item in items]}


def build_cart_summary_context(user):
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

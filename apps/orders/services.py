import secrets

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.inventory.services import deduct_stock_items, lock_stocks_for_items, restore_stock_for_order
from apps.store.models import CartItem, Notification, Order, OrderItem

from .payments import get_payment_gateway

ORDER_STATUS_STEPS = ["pending", "confirmed", "processing", "shipped", "delivered"]
VALID_ORDER_STATUSES = {code for code, _label in Order.STATUS_CHOICES}
DEFAULT_SHIPPING_FEE = 0


def generate_order_number():
    date_part = timezone.now().strftime("%Y%m%d")
    for _ in range(10):
        candidate = f"KR-{date_part}-{secrets.token_hex(3).upper()}"
        if not Order.objects.filter(order_number=candidate).exists():
            return candidate
    raise RuntimeError("Could not generate a unique order number.")


def calculate_shipping_fee(subtotal):
    return DEFAULT_SHIPPING_FEE


def create_order_from_cart(user, cleaned_data):
    """Atomically validate cart/stock, compute totals from DB prices, and create an Order."""
    idempotency_key = (cleaned_data.get("idempotency_key") or "").strip() or None
    if idempotency_key:
        existing = Order.objects.filter(user=user, idempotency_key=idempotency_key).first()
        if existing:
            return existing, False

    payment_method = cleaned_data["payment_method"]
    gateway = get_payment_gateway(payment_method)
    if gateway is None or not gateway.is_enabled:
        raise ValidationError(
            "Only Cash on Delivery (COD) is currently available. eSewa and Khalti are coming soon."
        )

    with transaction.atomic():
        cart_items = list(
            CartItem.objects.select_related("product")
            .select_for_update()
            .filter(user=user)
            .order_by("product_id", "size")
        )
        if not cart_items:
            raise ValidationError("Your cart is empty. Add products before checking out.")

        inactive_items = [item for item in cart_items if not item.product.is_active]
        if inactive_items:
            names = ", ".join(item.product.name for item in inactive_items)
            raise ValidationError(
                f"Some items in your cart are no longer available ({names}). Please remove them to continue."
            )

        stock_map = lock_stocks_for_items([(item.product_id, item.size) for item in cart_items])

        prepared_items = []
        subtotal = 0
        for cart_item in cart_items:
            unit_price = cart_item.product.price
            line_total = unit_price * cart_item.quantity
            subtotal += line_total
            prepared_items.append(
                {
                    "product": cart_item.product,
                    "product_name": cart_item.product.name,
                    "size": cart_item.size,
                    "unit_price": unit_price,
                    "quantity": cart_item.quantity,
                    "line_total": line_total,
                }
            )

        deduct_stock_items(prepared_items, stock_map)

        shipping_fee = calculate_shipping_fee(subtotal)
        total_amount = subtotal + shipping_fee

        order = Order.objects.create(
            order_number=generate_order_number(),
            user=user,
            full_name=cleaned_data["full_name"],
            phone=cleaned_data["phone"],
            email=cleaned_data.get("email", ""),
            province=cleaned_data["province"],
            district=cleaned_data["district"],
            municipality=cleaned_data["municipality"],
            ward_number=cleaned_data["ward_number"],
            street_address=cleaned_data["street_address"],
            notes=cleaned_data.get("notes", ""),
            payment_method=payment_method,
            payment_status="pending",
            subtotal=subtotal,
            shipping_fee=shipping_fee,
            total_amount=total_amount,
            status="pending",
            stock_deducted=True,
            idempotency_key=idempotency_key,
        )

        OrderItem.objects.bulk_create(
            [
                OrderItem(
                    order=order,
                    product=item["product"],
                    product_name=item["product_name"],
                    size=item["size"],
                    unit_price=item["unit_price"],
                    quantity=item["quantity"],
                    line_total=item["line_total"],
                )
                for item in prepared_items
            ]
        )

        CartItem.objects.filter(user=user).delete()

        Notification.objects.create(
            user=user,
            order=order,
            title=f"Order {order.order_number} placed",
            message=f"Your COD order for NPR {order.total_amount} has been received and is pending confirmation.",
        )

    return order, True


def transition_order_status(order, new_status):
    """Safely update order status and restore/re-deduct stock inside a transaction."""
    if new_status not in VALID_ORDER_STATUSES:
        raise ValidationError("Choose a valid order status.")

    with transaction.atomic():
        locked_order = Order.objects.select_for_update().get(pk=order.pk)
        old_status = locked_order.status

        if new_status == old_status:
            return locked_order

        if new_status == "cancelled" and locked_order.stock_deducted:
            restore_stock_for_order(locked_order)
            locked_order.stock_deducted = False

        elif old_status == "cancelled" and new_status != "cancelled" and not locked_order.stock_deducted:
            order_items = list(locked_order.items.select_related("product"))
            active_items = []
            for item in order_items:
                if not item.product or not item.product.is_active:
                    raise ValidationError(
                        f"Cannot reopen order because '{item.product_name}' is no longer available."
                    )
                active_items.append(
                    {
                        "product": item.product,
                        "size": item.size,
                        "quantity": item.quantity,
                    }
                )
            stock_map = lock_stocks_for_items([(i["product"].id, i["size"]) for i in active_items])
            deduct_stock_items(active_items, stock_map)
            locked_order.stock_deducted = True

        locked_order.status = new_status
        locked_order.save(update_fields=["status", "stock_deducted", "updated_at"])

        if locked_order.user_id:
            status_label = dict(Order.STATUS_CHOICES).get(new_status, new_status.title())
            Notification.objects.create(
                user_id=locked_order.user_id,
                order=locked_order,
                title=f"Order {locked_order.order_number}: {status_label}",
                message=f"Your order status was updated to {status_label}.",
            )
        return locked_order

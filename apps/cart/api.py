from django.core.serializers.json import DjangoJSONEncoder
from django.http import JsonResponse

from apps.dashboard.permissions import login_error
from apps.inventory.selectors import available_stock_for
from apps.products.api import read_json_body
from apps.store.models import CartItem, Product

from .selectors import cart_payload


def cart_api(request):
    error_response = login_error(request)
    if error_response:
        return error_response

    if request.method == "GET":
        return JsonResponse(cart_payload(request.user), encoder=DjangoJSONEncoder)

    if request.method not in {"POST", "DELETE"}:
        return JsonResponse({"error": "Method not allowed."}, status=405)

    payload = read_json_body(request)
    if payload is None:
        return JsonResponse({"error": "Request body must be valid JSON."}, status=400)

    try:
        product_id = int(payload.get("product_id"))
    except (TypeError, ValueError):
        return JsonResponse({"errors": {"product_id": "Choose a valid product."}}, status=400)

    size = str(payload.get("size") or "M").strip() or "M"
    if len(size) > CartItem._meta.get_field("size").max_length:
        return JsonResponse({"errors": {"size": "Invalid size."}}, status=400)
    try:
        product = Product.objects.get(id=product_id, is_active=True)
    except Product.DoesNotExist:
        return JsonResponse({"errors": {"product_id": "Product is not available."}}, status=404)

    allowed_sizes = {s.strip().upper(): s.strip() for s in product.sizes.split(",") if s.strip()}
    if request.method == "DELETE":
        CartItem.objects.filter(user=request.user, product=product, size=size).delete()
        return JsonResponse(cart_payload(request.user), encoder=DjangoJSONEncoder)

    if allowed_sizes and size.upper() not in allowed_sizes:
        return JsonResponse({"errors": {"size": "Choose an available size for this product."}}, status=400)
    size = allowed_sizes.get(size.upper(), size)

    try:
        quantity = int(payload.get("quantity", 1))
    except (TypeError, ValueError):
        return JsonResponse({"errors": {"quantity": "Quantity must be a whole number."}}, status=400)

    if quantity < 1:
        return JsonResponse({"errors": {"quantity": "Quantity must be at least 1."}}, status=400)
    if quantity > 99:
        return JsonResponse({"errors": {"quantity": "Quantity cannot be more than 99."}}, status=400)

    available = available_stock_for(product, size)
    if available < 1:
        return JsonResponse(
            {"errors": {"quantity": f"Size {size} is currently out of stock."}},
            status=400,
        )
    if quantity > available:
        return JsonResponse(
            {"errors": {"quantity": f"Only {available} item{'s' if available != 1 else ''} left in stock for size {size}."}},
            status=400,
        )

    cart_item, created = CartItem.objects.get_or_create(
        user=request.user,
        product=product,
        size=size,
        defaults={"quantity": quantity},
    )
    if not created:
        cart_item.quantity = quantity
        cart_item.save(update_fields=["quantity", "updated_at"])

    return JsonResponse(cart_payload(request.user), encoder=DjangoJSONEncoder)

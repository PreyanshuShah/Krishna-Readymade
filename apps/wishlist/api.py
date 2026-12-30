from django.core.serializers.json import DjangoJSONEncoder
from django.http import JsonResponse

from apps.dashboard.permissions import login_error
from apps.products.api import read_json_body
from apps.store.models import Product, WishlistItem

from .selectors import wishlist_payload


def wishlist_api(request):
    error_response = login_error(request)
    if error_response:
        return error_response

    if request.method == "GET":
        return JsonResponse(wishlist_payload(request.user), encoder=DjangoJSONEncoder)

    if request.method not in {"POST", "DELETE"}:
        return JsonResponse({"error": "Method not allowed."}, status=405)

    payload = read_json_body(request)
    if payload is None:
        return JsonResponse({"error": "Request body must be valid JSON."}, status=400)

    try:
        product_id = int(payload.get("product_id"))
    except (TypeError, ValueError):
        return JsonResponse({"errors": {"product_id": "Choose a valid product."}}, status=400)

    if request.method == "DELETE":
        WishlistItem.objects.filter(user=request.user, product_id=product_id).delete()
        return JsonResponse(wishlist_payload(request.user), encoder=DjangoJSONEncoder)

    try:
        product = Product.objects.get(id=product_id, is_active=True)
    except Product.DoesNotExist:
        return JsonResponse({"errors": {"product_id": "Product is not available."}}, status=404)

    WishlistItem.objects.get_or_create(user=request.user, product=product)
    return JsonResponse(wishlist_payload(request.user), encoder=DjangoJSONEncoder)


def wishlist_toggle_api(request):
    error_response = login_error(request)
    if error_response:
        return error_response

    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed."}, status=405)

    payload = read_json_body(request)
    if payload is None:
        return JsonResponse({"error": "Request body must be valid JSON."}, status=400)

    try:
        product_id = int(payload.get("product_id"))
    except (TypeError, ValueError):
        return JsonResponse({"errors": {"product_id": "Choose a valid product."}}, status=400)

    existing = WishlistItem.objects.filter(user=request.user, product_id=product_id).first()
    if existing:
        existing.delete()
        data = wishlist_payload(request.user)
        data["wishlisted"] = False
        return JsonResponse(data, encoder=DjangoJSONEncoder)

    try:
        product = Product.objects.get(id=product_id, is_active=True)
    except Product.DoesNotExist:
        return JsonResponse({"errors": {"product_id": "Product is not available."}}, status=404)

    WishlistItem.objects.get_or_create(user=request.user, product=product)
    data = wishlist_payload(request.user)
    data["wishlisted"] = True
    return JsonResponse(data, encoder=DjangoJSONEncoder)

import json

from django.core.serializers.json import DjangoJSONEncoder
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404

from apps.core.media import schedule_media_delete
from apps.dashboard.permissions import is_staff_user, staff_error
from apps.inventory.services import sync_product_size_stocks
from apps.store.models import NewDrop, Product

from .selectors import filter_products_queryset, new_drop_payload, product_payload
from .services import (
    apply_new_drop_payload,
    apply_product_payload,
    parse_size_stocks,
    unique_slug,
    validate_image_upload,
)


def read_json_body(request):
    if not request.body:
        return {}
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def read_product_payload(request):
    if request.content_type and request.content_type.startswith("multipart/form-data"):
        return request.POST
    return read_json_body(request)


def products_api(request):
    if request.method == "GET":
        return JsonResponse(
            {"products": [product_payload(product) for product in filter_products_queryset(request)]},
            encoder=DjangoJSONEncoder,
        )

    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed."}, status=405)

    error_response = staff_error(request)
    if error_response:
        return error_response

    payload = read_product_payload(request)
    if payload is None:
        return JsonResponse({"error": "Request body must be valid JSON or form data."}, status=400)

    product = Product()
    errors = apply_product_payload(product, payload)
    size_stocks_map, stock_errors = parse_size_stocks(payload)
    if stock_errors:
        errors.update(stock_errors)
    image_file, image_errors = validate_image_upload(request)
    if image_errors:
        errors.update(image_errors)
    if errors:
        return JsonResponse({"errors": errors}, status=400)

    if not product.slug:
        product.slug = unique_slug(product.name, product.id, payload.get("slug", ""))

    if image_file is not None:
        product.image = image_file

    product.save()
    sync_product_size_stocks(product, size_stock_map=size_stocks_map)
    return JsonResponse(product_payload(product), encoder=DjangoJSONEncoder, status=201)


def product_detail_api(request, product_id):
    if request.method == "GET":
        queryset = Product.objects.all() if is_staff_user(request) else Product.objects.filter(is_active=True)
        product = get_object_or_404(queryset, id=product_id)
        return JsonResponse(product_payload(product), encoder=DjangoJSONEncoder)

    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return JsonResponse({"error": "Method not allowed."}, status=405)

    error_response = staff_error(request)
    if error_response:
        return error_response

    product = get_object_or_404(Product, id=product_id)

    if request.method == "DELETE":
        old_storage = product.image.storage if product.image else None
        old_name = product.image.name if product.image else ""
        product.delete()
        schedule_media_delete(old_storage, old_name)
        return HttpResponse(status=204)

    payload = read_product_payload(request)
    if payload is None:
        return JsonResponse({"error": "Request body must be valid JSON or form data."}, status=400)

    errors = apply_product_payload(product, payload, partial=request.method == "PATCH")
    size_stocks_map, stock_errors = parse_size_stocks(payload)
    if stock_errors:
        errors.update(stock_errors)
    image_file, image_errors = validate_image_upload(request)
    if image_errors:
        errors.update(image_errors)
    if errors:
        return JsonResponse({"errors": errors}, status=400)

    old_storage = product.image.storage if product.image else None
    old_name = product.image.name if product.image else ""
    if image_file is not None:
        product.image = image_file

    product.save()
    if image_file is not None and old_name and old_name != product.image.name:
        schedule_media_delete(old_storage, old_name)
    sync_product_size_stocks(product, size_stock_map=size_stocks_map)
    return JsonResponse(product_payload(product), encoder=DjangoJSONEncoder)


def new_drop_api(request):
    error_response = staff_error(request)
    if error_response:
        return error_response

    drop = NewDrop.objects.filter(is_active=True).first() or NewDrop.objects.first()

    if request.method == "GET":
        if not drop:
            drop = NewDrop.objects.create()
        return JsonResponse({"drop": new_drop_payload(drop)}, encoder=DjangoJSONEncoder)

    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed."}, status=405)

    payload = read_product_payload(request)
    if payload is None:
        return JsonResponse({"error": "Request body must be valid JSON or form data."}, status=400)

    if not drop:
        drop = NewDrop()

    errors = apply_new_drop_payload(drop, payload)
    image_file, image_errors = validate_image_upload(request)
    if image_errors:
        errors.update(image_errors)
    if errors:
        return JsonResponse({"errors": errors}, status=400)

    old_storage = drop.image.storage if drop.image else None
    old_name = drop.image.name if drop.image else ""
    if image_file is not None:
        drop.image = image_file

    drop.save()
    if image_file is not None and old_name and old_name != drop.image.name:
        schedule_media_delete(old_storage, old_name)
    return JsonResponse({"drop": new_drop_payload(drop)}, encoder=DjangoJSONEncoder)

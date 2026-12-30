import json

from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import Q, Sum
from django.db.models.functions import Coalesce
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.text import slugify

from .media import stored_image_url
from .models import CartItem, NewDrop, Product, WishlistItem
from .services import available_stock_for, sync_product_size_stocks
from .validators import validate_safe_url, validate_uploaded_image

ALLOWED_BG_CLASSES = {"p-bg-1", "p-bg-2", "p-bg-3", "p-bg-4"}


def product_payload(product):
    old_price = product.old_price or product.price
    size_stocks = product.size_stock_map()
    return {
        "id": product.id,
        "name": product.name,
        "slug": product.slug,
        "description": product.description,
        "price": product.price,
        "old": old_price,
        "old_price": old_price,
        "cat": product.category,
        "category": product.category,
        "badge": product.badge,
        "icon": product.icon,
        "bg": product.bg,
        "emoji": product.emoji,
        "image_url": stored_image_url(product.image, fallback="products/cap2.jpeg"),
        "sizes": product.size_list(),
        "colors": product.color_list(),
        "size_stocks": size_stocks,
        "total_stock": sum(size_stocks.values()),
        "stock_status": product.stock_status,
        "is_active": product.is_active,
        "created_at": product.created_at,
        "updated_at": product.updated_at,
    }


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


def new_drop_payload(drop):
    return {
        "id": drop.id,
        "title": drop.title,
        "season": drop.season,
        "season_code": drop.season_code,
        "description": drop.description,
        "features": drop.features,
        "badge": drop.badge,
        "visual_number": drop.visual_number,
        "icon": drop.icon,
        "button_text": drop.button_text,
        "button_url": drop.button_url,
        "image_url": stored_image_url(drop.image, fallback="drops/cap2.jpeg"),
        "is_active": drop.is_active,
        "created_at": drop.created_at,
        "updated_at": drop.updated_at,
    }


def products_payload(include_inactive=False):
    products = Product.objects.prefetch_related("size_stocks").order_by("id")
    if not include_inactive:
        products = products.filter(is_active=True)
    return [product_payload(product) for product in products]


def is_staff_user(request):
    return bool(request.user.is_authenticated and request.user.is_staff)


def filter_products_queryset(request):
    products = Product.objects.prefetch_related("size_stocks").annotate(
        total_stock_qty=Coalesce(Sum("size_stocks__quantity"), 0)
    )
    requested_all = request.GET.get("all") in {"1", "true", "yes"}
    include_inactive = requested_all and is_staff_user(request)

    if not include_inactive:
        products = products.filter(is_active=True)

    category = (request.GET.get("category") or request.GET.get("cat") or "").strip().lower()
    if category and category != "all":
        products = products.filter(category=category)

    badge = request.GET.get("badge")
    if badge is not None and badge != "all":
        products = products.filter(badge=badge)

    query = (request.GET.get("q") or "").strip()
    if query:
        products = products.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(category__icontains=query)
        )

    min_price = (request.GET.get("min_price") or "").strip()
    if min_price:
        try:
            products = products.filter(price__gte=max(0, int(min_price)))
        except ValueError:
            pass

    max_price = (request.GET.get("max_price") or "").strip()
    if max_price:
        try:
            products = products.filter(price__lte=max(0, int(max_price)))
        except ValueError:
            pass

    available = (request.GET.get("available") or "").strip().lower()
    if available in {"in_stock", "1", "true"}:
        products = products.filter(total_stock_qty__gt=0)
    elif available in {"out_of_stock", "0", "false"}:
        products = products.filter(total_stock_qty=0)

    size_filter = (request.GET.get("size") or "").strip().upper()
    if size_filter and size_filter != "ALL":
        matching_ids = []
        for product in products:
            if size_filter in {s.upper() for s in product.size_list()}:
                matching_ids.append(product.id)
        products = products.filter(id__in=matching_ids)

    sort = (request.GET.get("sort") or "").strip().lower()
    if sort == "price_asc":
        products = products.order_by("price", "id")
    elif sort == "price_desc":
        products = products.order_by("-price", "id")
    elif sort == "newest":
        products = products.order_by("-created_at", "-id")
    else:
        products = products.order_by("-created_at", "id")

    return products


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


def choice_values(choices):
    return {value for value, _label in choices}


def staff_error(request):
    if request.user.is_authenticated and request.user.is_staff:
        return None
    return JsonResponse({"error": "Staff login required."}, status=403)


def login_error(request):
    if request.user.is_authenticated:
        return None
    return JsonResponse({"error": "Login required."}, status=403)


def unique_slug(name, product_id=None, requested_slug=""):
    base_slug = slugify(requested_slug or name) or "product"
    candidate = base_slug
    suffix = 2

    while Product.objects.filter(slug=candidate).exclude(id=product_id).exists():
        candidate = f"{base_slug}-{suffix}"
        suffix += 1

    return candidate


def _check_max_length(model_cls, field_name, value, errors):
    max_length = model_cls._meta.get_field(field_name).max_length
    if max_length and len(value) > max_length:
        errors[field_name] = f"Must be {max_length} characters or fewer."
        return False
    return True


def apply_product_payload(product, payload, partial=False):
    errors = {}

    required_fields = ["name", "price"] if not partial else []
    for field in required_fields:
        if payload.get(field) in (None, ""):
            errors[field] = "This field is required."

    if "name" in payload:
        name = str(payload.get("name", "")).strip()
        if not name:
            errors["name"] = "Name cannot be blank."
        elif _check_max_length(Product, "name", name, errors):
            product.name = name

    if "price" in payload:
        try:
            price = int(payload["price"])
        except (TypeError, ValueError):
            errors["price"] = "Price must be a whole number."
        else:
            if price < 0:
                errors["price"] = "Price cannot be negative."
            else:
                product.price = price

    if "old_price" in payload or "old" in payload:
        old_price = payload.get("old_price", payload.get("old"))
        if old_price in (None, ""):
            product.old_price = None
        else:
            try:
                old_price = int(old_price)
            except (TypeError, ValueError):
                errors["old_price"] = "Old price must be a whole number."
            else:
                if old_price < 0:
                    errors["old_price"] = "Old price cannot be negative."
                else:
                    product.old_price = old_price

    if "category" in payload or "cat" in payload:
        category = payload.get("category", payload.get("cat"))
        if category not in choice_values(Product.CATEGORY_CHOICES):
            errors["category"] = "Choose a valid category."
        else:
            product.category = category

    if "badge" in payload:
        badge = payload.get("badge") or ""
        if badge not in choice_values(Product.BADGE_CHOICES):
            errors["badge"] = "Choose a valid badge."
        else:
            product.badge = badge

    if "bg" in payload:
        bg = str(payload.get("bg", "")).strip()
        if bg and bg not in ALLOWED_BG_CLASSES:
            errors["bg"] = "Choose a valid card background."
        elif bg:
            product.bg = bg

    for field in ("icon", "emoji", "sizes", "colors", "stock_status"):
        if field in payload:
            value = str(payload.get(field, "")).strip()
            if value and _check_max_length(Product, field, value, errors):
                setattr(product, field, value)

    if "description" in payload:
        product.description = str(payload.get("description", "")).strip()

    if "is_active" in payload:
        product.is_active = str(payload["is_active"]).lower() in {"1", "true", "yes", "on"}

    if errors:
        return errors

    if "slug" in payload or not product.slug:
        product.slug = unique_slug(product.name, product.id, payload.get("slug", ""))
    elif "name" in payload and not partial:
        product.slug = unique_slug(product.name, product.id)

    return {}


def apply_new_drop_payload(drop, payload):
    errors = {}

    for field in ("title", "season", "season_code", "description", "features", "badge", "visual_number", "icon", "button_text"):
        if field in payload:
            value = str(payload.get(field, "")).strip()
            if not value:
                errors[field] = "This field is required."
            elif _check_max_length(NewDrop, field, value, errors):
                setattr(drop, field, value)

    if "button_url" in payload:
        raw_url = str(payload.get("button_url", "")).strip()
        try:
            clean_url = validate_safe_url(raw_url, allow_blank=True)
        except ValidationError as exc:
            errors["button_url"] = exc.messages[0]
        else:
            if _check_max_length(NewDrop, "button_url", clean_url, errors):
                drop.button_url = clean_url

    if "is_active" in payload:
        drop.is_active = str(payload["is_active"]).lower() in {"1", "true", "yes", "on"}

    return errors


def _parse_size_stocks(payload):
    raw = payload.get("size_stocks")
    if raw in (None, ""):
        return None, None
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            return None, {"size_stocks": "Invalid size stock data."}
    if not isinstance(raw, dict):
        return None, {"size_stocks": "Invalid size stock data."}
    parsed = {}
    for size, qty in raw.items():
        try:
            value = int(qty)
        except (TypeError, ValueError):
            return None, {"size_stocks": f"Stock for size {size} must be a whole number."}
        if value < 0:
            return None, {"size_stocks": f"Stock for size {size} cannot be negative."}
        parsed[str(size).strip()] = value
    return parsed, None


def _validate_image_upload(request):
    if "image" not in request.FILES:
        return None, None
    uploaded = request.FILES["image"]
    try:
        validate_uploaded_image(uploaded)
    except ValidationError as exc:
        return None, {"image": exc.messages[0]}
    return uploaded, None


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
    size_stocks_map, stock_errors = _parse_size_stocks(payload)
    if stock_errors:
        errors.update(stock_errors)
    image_file, image_errors = _validate_image_upload(request)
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
        product.delete()
        return HttpResponse(status=204)

    payload = read_product_payload(request)
    if payload is None:
        return JsonResponse({"error": "Request body must be valid JSON or form data."}, status=400)

    errors = apply_product_payload(product, payload, partial=request.method == "PATCH")
    size_stocks_map, stock_errors = _parse_size_stocks(payload)
    if stock_errors:
        errors.update(stock_errors)
    image_file, image_errors = _validate_image_upload(request)
    if image_errors:
        errors.update(image_errors)
    if errors:
        return JsonResponse({"errors": errors}, status=400)

    if image_file is not None:
        product.image = image_file

    product.save()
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
    image_file, image_errors = _validate_image_upload(request)
    if image_errors:
        errors.update(image_errors)
    if errors:
        return JsonResponse({"errors": errors}, status=400)

    if image_file is not None:
        drop.image = image_file

    drop.save()
    return JsonResponse({"drop": new_drop_payload(drop)}, encoder=DjangoJSONEncoder)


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

    product_id = payload.get("product_id")
    try:
        product_id = int(product_id)
    except (TypeError, ValueError):
        return JsonResponse({"errors": {"product_id": "Choose a valid product."}}, status=400)

    size = str(payload.get("size") or "M").strip() or "M"
    if len(size) > CartItem._meta.get_field("size").max_length:
        return JsonResponse({"errors": {"size": "Invalid size."}}, status=400)
    try:
        product = Product.objects.get(id=product_id, is_active=True)
    except Product.DoesNotExist:
        return JsonResponse({"errors": {"product_id": "Product is not available."}}, status=404)

    allowed_sizes = {
        s.strip().upper(): s.strip()
        for s in product.sizes.split(",")
        if s.strip()
    }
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

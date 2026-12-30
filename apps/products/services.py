import json

from django.core.exceptions import ValidationError
from django.utils.text import slugify

from apps.core.validators import validate_safe_url, validate_uploaded_image
from apps.store.models import NewDrop, Product

ALLOWED_BG_CLASSES = {"p-bg-1", "p-bg-2", "p-bg-3", "p-bg-4"}


def choice_values(choices):
    return {value for value, _label in choices}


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


def parse_size_stocks(payload):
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


def validate_image_upload(request):
    if "image" not in request.FILES:
        return None, None
    uploaded = request.FILES["image"]
    try:
        validate_uploaded_image(uploaded)
    except ValidationError as exc:
        return None, {"image": exc.messages[0]}
    return uploaded, None

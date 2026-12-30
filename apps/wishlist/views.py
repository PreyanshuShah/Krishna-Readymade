from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.inventory.selectors import available_stock_for
from apps.store.models import CartItem, Product, WishlistItem


@login_required
def wishlist(request):
    entries = (
        WishlistItem.objects.select_related("product")
        .prefetch_related("product__size_stocks")
        .filter(user=request.user)
        .order_by("-created_at")
    )
    items = []
    for entry in entries:
        product = entry.product
        stock_map = product.size_stock_map()
        size_options = [{"size": size, "stock": stock_map.get(size, 0)} for size in product.size_list()]
        total_stock = sum(opt["stock"] for opt in size_options)
        first_available = next((opt["size"] for opt in size_options if opt["stock"] > 0), "")
        items.append(
            {
                "id": entry.id,
                "product": product,
                "size_options": size_options,
                "first_available": first_available,
                "total_stock": total_stock,
                "is_available": product.is_active and total_stock > 0,
            }
        )
    return render(request, "wishlist/wishlist.html", {"items": items})


@login_required
@require_POST
def wishlist_move_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if not product.is_active:
        messages.error(request, f"{product.name} is no longer available.")
        return redirect("wishlist")

    requested_size = (request.POST.get("size") or "").strip()
    allowed_sizes = {s.upper(): s for s in product.size_list()}
    if not requested_size or requested_size.upper() not in allowed_sizes:
        messages.error(request, "Select an available size before moving to cart.")
        return redirect("wishlist")
    size = allowed_sizes[requested_size.upper()]

    available = available_stock_for(product, size)
    if available < 1:
        messages.error(request, f"{product.name} (Size {size}) is currently out of stock.")
        return redirect("wishlist")

    cart_item, created = CartItem.objects.get_or_create(
        user=request.user,
        product=product,
        size=size,
        defaults={"quantity": 1},
    )
    if not created:
        if cart_item.quantity + 1 > available:
            messages.error(
                request,
                f"Only {available} available for {product.name} (Size {size}). Your cart already has {cart_item.quantity}.",
            )
            return redirect("wishlist")
        cart_item.quantity += 1
        cart_item.save(update_fields=["quantity", "updated_at"])

    WishlistItem.objects.filter(user=request.user, product=product).delete()
    messages.success(request, f"Moved {product.name} (Size {size}) to your cart.")
    return redirect("wishlist")


@login_required
@require_POST
def wishlist_remove(request, product_id):
    WishlistItem.objects.filter(user=request.user, product_id=product_id).delete()
    messages.info(request, "Removed item from your wishlist.")
    return redirect("wishlist")

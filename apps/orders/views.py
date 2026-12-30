import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.accounts.models import CustomerProfile
from apps.cart.selectors import build_cart_summary_context
from apps.store.models import Notification, Order

from .forms import CheckoutForm
from .services import ORDER_STATUS_STEPS, create_order_from_cart


def _get_authorized_order(request, order_number):
    if request.user.is_staff:
        return get_object_or_404(Order.objects.prefetch_related("items"), order_number=order_number)
    return get_object_or_404(
        Order.objects.prefetch_related("items"),
        order_number=order_number,
        user=request.user,
    )


@login_required
def checkout(request):
    cart_ctx = build_cart_summary_context(request.user)
    if not cart_ctx["items"]:
        messages.info(request, "Your cart is empty. Add products before checking out.")
        return redirect("shop")

    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if form.is_valid():
            try:
                order, created = create_order_from_cart(request.user, form.cleaned_data)
            except ValidationError as exc:
                form.add_error(None, exc.messages[0])
            else:
                if created:
                    messages.success(request, f"Order {order.order_number} placed successfully!")
                return redirect("order_confirmation", order_number=order.order_number)
    else:
        profile, _created = CustomerProfile.objects.get_or_create(user=request.user)
        full_name = f"{request.user.first_name} {request.user.last_name}".strip()
        form = CheckoutForm(
            initial={
                "full_name": full_name,
                "phone": profile.phone,
                "email": request.user.email or "",
                "province": profile.province,
                "district": profile.district,
                "municipality": profile.municipality,
                "ward_number": profile.ward_number or "",
                "street_address": profile.street_address,
                "payment_method": "cod",
                "idempotency_key": uuid.uuid4().hex,
            }
        )

    return render(request, "orders/checkout.html", {**cart_ctx, "form": form})


@login_required
def order_confirmation(request, order_number):
    order = _get_authorized_order(request, order_number)
    return render(request, "orders/order_confirmation.html", {"order": order})


@login_required
def my_orders(request):
    orders = Order.objects.filter(user=request.user).prefetch_related("items")
    notifications = Notification.objects.filter(user=request.user)[:8]
    unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
    return render(
        request,
        "orders/order_history.html",
        {
            "orders": orders,
            "notifications": notifications,
            "unread_count": unread_count,
        },
    )


@login_required
def order_detail(request, order_number):
    order = _get_authorized_order(request, order_number)
    current_step_index = (
        ORDER_STATUS_STEPS.index(order.status) if order.status in ORDER_STATUS_STEPS else -1
    )
    status_steps = [
        {
            "code": code,
            "label": code.capitalize(),
            "completed": current_step_index >= idx,
            "current": current_step_index == idx,
        }
        for idx, code in enumerate(ORDER_STATUS_STEPS)
    ]
    return render(
        request,
        "orders/order_tracking.html",
        {
            "order": order,
            "status_steps": status_steps,
        },
    )


@login_required
@require_POST
def mark_notifications_read(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    messages.success(request, "Notifications marked as read.")
    next_url = request.POST.get("next") or ""
    if url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect("profile")

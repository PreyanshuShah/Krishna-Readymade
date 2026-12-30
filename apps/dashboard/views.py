from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import ValidationError
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render

from apps.inventory.selectors import count_low_stock_variants, get_low_stock_variants
from apps.orders.forms import OrderStatusForm
from apps.orders.services import transition_order_status
from apps.store.models import Order, Product


@staff_member_required
def admin_dashboard(request):
    all_orders = Order.objects.all()
    revenue = (
        all_orders.exclude(status="cancelled").aggregate(total=Sum("total_amount"))["total"]
        or 0
    )
    context = {
        "active_admin_page": "overview",
        "counts": {
            "total_orders": all_orders.count(),
            "pending_orders": all_orders.filter(status="pending").count(),
            "active_orders": all_orders.filter(status__in=["confirmed", "processing", "shipped"]).count(),
            "delivered_orders": all_orders.filter(status="delivered").count(),
            "cancelled_orders": all_orders.filter(status="cancelled").count(),
            "total_products": Product.objects.count(),
            "active_products": Product.objects.filter(is_active=True).count(),
            "low_stock_count": count_low_stock_variants(threshold=3),
            "revenue": revenue,
        },
        "recent_orders": all_orders.prefetch_related("items")[:8],
        "low_stocks": get_low_stock_variants(threshold=3, limit=12),
    }
    return render(request, "dashboard/overview.html", context)


@staff_member_required
def admin_products(request):
    context = {
        "active_admin_page": "products",
        "category_choices": Product.CATEGORY_CHOICES,
        "badge_choices": Product.BADGE_CHOICES,
    }
    return render(request, "dashboard/products.html", context)


@staff_member_required
def admin_product_add(request):
    context = {
        "active_admin_page": "products",
        "form_title": "Add Product",
        "product_id": "",
        "category_choices": Product.CATEGORY_CHOICES,
        "badge_choices": Product.BADGE_CHOICES,
    }
    return render(request, "dashboard/product_form.html", context)


@staff_member_required
def admin_product_edit(request, product_id):
    get_object_or_404(Product, id=product_id)
    context = {
        "active_admin_page": "products",
        "form_title": "Edit Product",
        "product_id": product_id,
        "category_choices": Product.CATEGORY_CHOICES,
        "badge_choices": Product.BADGE_CHOICES,
    }
    return render(request, "dashboard/product_form.html", context)


@staff_member_required
def admin_new_drop(request):
    return render(request, "dashboard/new_drop.html", {"active_admin_page": "new_drop"})


@staff_member_required
def admin_orders(request):
    orders_qs = Order.objects.prefetch_related("items").order_by("-created_at")
    query = (request.GET.get("q") or "").strip()
    status_filter = (request.GET.get("status") or "").strip()

    if query:
        orders_qs = orders_qs.filter(
            Q(order_number__icontains=query)
            | Q(full_name__icontains=query)
            | Q(phone__icontains=query)
            | Q(email__icontains=query)
        )
    if status_filter and status_filter != "all":
        orders_qs = orders_qs.filter(status=status_filter)

    all_orders = Order.objects.all()
    counts = {
        "total": all_orders.count(),
        "pending": all_orders.filter(status="pending").count(),
        "active": all_orders.filter(status__in=["confirmed", "processing", "shipped"]).count(),
        "delivered": all_orders.filter(status="delivered").count(),
        "cancelled": all_orders.filter(status="cancelled").count(),
    }

    context = {
        "active_admin_page": "orders",
        "orders": orders_qs,
        "counts": counts,
        "status_choices": Order.STATUS_CHOICES,
        "status_filter": status_filter or "all",
        "search_query": query,
    }
    return render(request, "dashboard/orders.html", context)


@staff_member_required
def admin_order_detail(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related("items__product"), order_number=order_number)
    if request.method == "POST":
        form = OrderStatusForm(request.POST)
        if form.is_valid():
            new_status = form.cleaned_data["status"]
            try:
                order = transition_order_status(order, new_status)
            except ValidationError as exc:
                messages.error(request, exc.messages[0])
            else:
                messages.success(request, f"Order status updated to {order.get_status_display()}.")
                return redirect("admin_order_detail", order_number=order.order_number)
    else:
        form = OrderStatusForm(initial={"status": order.status})

    context = {
        "active_admin_page": "orders",
        "order": order,
        "form": form,
        "status_choices": Order.STATUS_CHOICES,
    }
    return render(request, "dashboard/order_detail.html", context)

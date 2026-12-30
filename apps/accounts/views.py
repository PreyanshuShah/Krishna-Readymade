from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.store.models import Notification, Order, WishlistItem

from .forms import ProfileForm
from .models import CustomerProfile


def _safe_next_url(request):
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url
    return reverse("home")


def _login_redirect_url(request, user):
    if user.is_staff:
        return reverse("admin_products")
    return _safe_next_url(request)


def login_view(request):
    if request.user.is_authenticated:
        return redirect(_login_redirect_url(request, request.user))

    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        login(request, user)
        return redirect(_login_redirect_url(request, user))

    return render(
        request,
        "accounts/login.html",
        {
            "form": form,
            "next": _safe_next_url(request),
        },
    )


def register_view(request):
    if request.user.is_authenticated:
        return redirect(_safe_next_url(request))

    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        user.is_staff = False
        user.is_superuser = False
        user.save()
        login(request, user)
        return redirect(_login_redirect_url(request, user))

    return render(
        request,
        "accounts/register.html",
        {
            "form": form,
            "next": _safe_next_url(request),
        },
    )


@require_POST
def logout_view(request):
    logout(request)
    return redirect("home")


@login_required
def profile_view(request):
    profile, _created = CustomerProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        form = ProfileForm(request.POST)
        if form.is_valid():
            request.user.first_name = form.cleaned_data["first_name"].strip()
            request.user.last_name = form.cleaned_data["last_name"].strip()
            request.user.email = form.cleaned_data["email"].strip()
            request.user.save(update_fields=["first_name", "last_name", "email"])

            profile.phone = form.cleaned_data["phone"]
            profile.province = form.cleaned_data["province"]
            profile.district = form.cleaned_data["district"].strip()
            profile.municipality = form.cleaned_data["municipality"].strip()
            profile.ward_number = form.cleaned_data["ward_number"]
            profile.street_address = form.cleaned_data["street_address"].strip()
            profile.save()
            messages.success(request, "Your profile and delivery address have been saved.")
            return redirect("profile")
    else:
        form = ProfileForm(
            initial={
                "first_name": request.user.first_name,
                "last_name": request.user.last_name,
                "email": request.user.email,
                "phone": profile.phone,
                "province": profile.province,
                "district": profile.district,
                "municipality": profile.municipality,
                "ward_number": profile.ward_number,
                "street_address": profile.street_address,
            }
        )

    notifications = Notification.objects.filter(user=request.user)[:10]
    unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
    order_count = Order.objects.filter(user=request.user).count()
    wishlist_count = WishlistItem.objects.filter(user=request.user).count()

    return render(
        request,
        "accounts/profile.html",
        {
            "form": form,
            "profile": profile,
            "notifications": notifications,
            "unread_count": unread_count,
            "order_count": order_count,
            "wishlist_count": wishlist_count,
        },
    )

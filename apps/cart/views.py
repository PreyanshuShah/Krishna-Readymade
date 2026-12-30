from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .selectors import build_cart_summary_context


@login_required
def cart(request):
    return render(request, "cart/cart.html", build_cart_summary_context(request.user))

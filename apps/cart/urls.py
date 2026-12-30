from django.urls import path

from . import api, views

urlpatterns = [
    path("cart/", views.cart, name="cart"),
    path("api/cart/", api.cart_api, name="cart_api"),
]

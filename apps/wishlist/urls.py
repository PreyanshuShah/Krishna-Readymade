from django.urls import path

from . import api, views

urlpatterns = [
    path("wishlist/", views.wishlist, name="wishlist"),
    path("wishlist/<int:product_id>/move-to-cart/", views.wishlist_move_to_cart, name="wishlist_move_to_cart"),
    path("wishlist/<int:product_id>/remove/", views.wishlist_remove, name="wishlist_remove"),
    path("api/wishlist/", api.wishlist_api, name="wishlist_api"),
    path("api/wishlist/toggle/", api.wishlist_toggle_api, name="wishlist_toggle_api"),
]

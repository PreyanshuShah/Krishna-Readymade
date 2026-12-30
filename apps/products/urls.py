from django.urls import path

from . import api, views

urlpatterns = [
    path("shop/", views.shop, name="shop"),
    path("products/<slug:slug>/", views.product_detail, name="product_detail"),
    path("api/products/", api.products_api, name="products_api"),
    path("api/products/<int:product_id>/", api.product_detail_api, name="product_detail_api"),
    path("api/new-drop/", api.new_drop_api, name="new_drop_api"),
]

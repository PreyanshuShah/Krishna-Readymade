from django.urls import path

from . import views

urlpatterns = [
    path("dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path("admin-products/", views.admin_products, name="admin_products"),
    path("dashboard/products/", views.admin_products, name="admin_products_dashboard"),
    path("dashboard/products/add/", views.admin_product_add, name="admin_product_add"),
    path("dashboard/products/<int:product_id>/edit/", views.admin_product_edit, name="admin_product_edit"),
    path("dashboard/new-drop/", views.admin_new_drop, name="admin_new_drop"),
    path("dashboard/orders/", views.admin_orders, name="admin_orders"),
    path("dashboard/orders/<str:order_number>/", views.admin_order_detail, name="admin_order_detail"),
]

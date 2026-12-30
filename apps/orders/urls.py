from django.urls import path

from . import views

urlpatterns = [
    path("checkout/", views.checkout, name="checkout"),
    path("notifications/read/", views.mark_notifications_read, name="mark_notifications_read"),
    path("orders/", views.my_orders, name="my_orders"),
    path("orders/<str:order_number>/confirmation/", views.order_confirmation, name="order_confirmation"),
    path("orders/<str:order_number>/", views.order_detail, name="order_detail"),
]

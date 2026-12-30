from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("new-drop/", views.new_drop, name="new_drop"),
    path("gallery/", views.gallery, name="gallery"),
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("shipping-policy/", views.shipping_policy, name="shipping_policy"),
    path("returns-policy/", views.returns_policy, name="returns_policy"),
    path("privacy-policy/", views.privacy_policy, name="privacy_policy"),
    path("terms/", views.terms, name="terms"),
]

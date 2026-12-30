from django.contrib import admin

from .models import CustomerProfile


@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "phone", "province", "district", "updated_at")
    search_fields = ("user__username", "user__email", "phone", "district")
    list_filter = ("province",)

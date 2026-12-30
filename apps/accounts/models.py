from django.conf import settings
from django.db import models

from apps.core.constants import PROVINCE_CHOICES


class CustomerProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    phone = models.CharField(max_length=20, blank=True, default="")
    province = models.CharField(max_length=60, choices=PROVINCE_CHOICES, blank=True, default="")
    district = models.CharField(max_length=80, blank=True, default="")
    municipality = models.CharField(max_length=120, blank=True, default="")
    ward_number = models.PositiveIntegerField(null=True, blank=True)
    street_address = models.CharField(max_length=255, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile for {self.user.username}"

    @property
    def has_saved_address(self):
        return bool(self.province and self.district and self.municipality and self.ward_number and self.street_address)

    @property
    def formatted_address(self):
        if not self.has_saved_address:
            return ""
        return f"{self.street_address}, Ward {self.ward_number}, {self.municipality}, {self.district}, {self.province} Province"

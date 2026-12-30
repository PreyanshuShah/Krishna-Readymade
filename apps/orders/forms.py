from django import forms
from django.core.exceptions import ValidationError

from apps.core.constants import PROVINCE_CHOICES
from apps.core.validators import validate_nepal_phone
from apps.store.models import Order


class CheckoutForm(forms.Form):
    full_name = forms.CharField(
        max_length=120,
        label="Full Name",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Ram Bahadur Thapa", "autocomplete": "name"}),
    )
    phone = forms.CharField(
        max_length=20,
        label="Phone Number",
        widget=forms.TextInput(attrs={"placeholder": "98XXXXXXXX", "inputmode": "tel", "autocomplete": "tel"}),
    )
    email = forms.EmailField(
        required=False,
        max_length=254,
        label="Email (optional)",
        widget=forms.EmailInput(attrs={"placeholder": "you@example.com", "autocomplete": "email"}),
    )
    province = forms.ChoiceField(
        choices=[("", "Select Province"), *PROVINCE_CHOICES],
        label="Province",
    )
    district = forms.CharField(
        max_length=80,
        label="District",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Kathmandu"}),
    )
    municipality = forms.CharField(
        max_length=120,
        label="Municipality / Rural Municipality",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Kathmandu Metropolitan City"}),
    )
    ward_number = forms.IntegerField(
        min_value=1,
        max_value=35,
        label="Ward Number",
        widget=forms.NumberInput(attrs={"placeholder": "e.g. 10", "inputmode": "numeric"}),
    )
    street_address = forms.CharField(
        max_length=255,
        label="Street / Delivery Address",
        widget=forms.TextInput(attrs={"placeholder": "Tole, landmark, house number", "autocomplete": "street-address"}),
    )
    notes = forms.CharField(
        required=False,
        max_length=500,
        label="Delivery Notes (optional)",
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Preferred delivery time or directions"}),
    )
    payment_method = forms.ChoiceField(
        choices=Order.PAYMENT_METHOD_CHOICES,
        initial="cod",
        label="Payment Method",
    )
    idempotency_key = forms.CharField(
        required=False,
        max_length=64,
        widget=forms.HiddenInput(),
    )

    def clean_full_name(self):
        value = self.cleaned_data["full_name"].strip()
        if len(value) < 2:
            raise ValidationError("Enter your full name.")
        return value

    def clean_phone(self):
        return validate_nepal_phone(self.cleaned_data["phone"])

    def clean_district(self):
        value = self.cleaned_data["district"].strip()
        if not value:
            raise ValidationError("District is required.")
        return value

    def clean_municipality(self):
        value = self.cleaned_data["municipality"].strip()
        if not value:
            raise ValidationError("Municipality is required.")
        return value

    def clean_street_address(self):
        value = self.cleaned_data["street_address"].strip()
        if len(value) < 3:
            raise ValidationError("Enter a more specific street or delivery address.")
        return value

    def clean_payment_method(self):
        method = self.cleaned_data["payment_method"]
        if method != "cod":
            raise ValidationError(
                "Only Cash on Delivery (COD) is currently available. eSewa and Khalti integrations are coming soon."
            )
        return method


class OrderStatusForm(forms.Form):
    status = forms.ChoiceField(choices=Order.STATUS_CHOICES, label="Order Status")

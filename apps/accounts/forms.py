from django import forms

from apps.core.constants import PROVINCE_CHOICES
from apps.core.validators import validate_nepal_phone


class ProfileForm(forms.Form):
    first_name = forms.CharField(
        required=False,
        max_length=150,
        label="First Name",
        widget=forms.TextInput(attrs={"placeholder": "First name", "autocomplete": "given-name"}),
    )
    last_name = forms.CharField(
        required=False,
        max_length=150,
        label="Last Name",
        widget=forms.TextInput(attrs={"placeholder": "Last name", "autocomplete": "family-name"}),
    )
    email = forms.EmailField(
        required=False,
        max_length=254,
        label="Email",
        widget=forms.EmailInput(attrs={"placeholder": "you@example.com", "autocomplete": "email"}),
    )
    phone = forms.CharField(
        required=False,
        max_length=20,
        label="Phone Number (Nepal)",
        widget=forms.TextInput(attrs={"placeholder": "98XXXXXXXX", "inputmode": "tel", "autocomplete": "tel"}),
    )
    province = forms.ChoiceField(
        required=False,
        choices=[("", "Select Province"), *PROVINCE_CHOICES],
        label="Province",
    )
    district = forms.CharField(
        required=False,
        max_length=80,
        label="District",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Kathmandu"}),
    )
    municipality = forms.CharField(
        required=False,
        max_length=120,
        label="Municipality / Rural Municipality",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Kathmandu Metropolitan City"}),
    )
    ward_number = forms.IntegerField(
        required=False,
        min_value=1,
        max_value=35,
        label="Ward Number",
        widget=forms.NumberInput(attrs={"placeholder": "1–35", "inputmode": "numeric"}),
    )
    street_address = forms.CharField(
        required=False,
        max_length=255,
        label="Street / Delivery Address",
        widget=forms.TextInput(attrs={"placeholder": "Tole, landmark, house number", "autocomplete": "street-address"}),
    )

    def clean_phone(self):
        value = (self.cleaned_data.get("phone") or "").strip()
        if not value:
            return ""
        return validate_nepal_phone(value)

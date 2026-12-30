import json

from django.core.serializers.json import DjangoJSONEncoder
from django.shortcuts import render

from apps.products.selectors import products_payload

from .selectors import get_category_cards


def collection(request):
    context = {
        "categories": get_category_cards(),
        "products_json": json.dumps(products_payload(), cls=DjangoJSONEncoder),
        "selected_category": request.GET.get("category", ""),
    }
    return render(request, "products/category.html", context)

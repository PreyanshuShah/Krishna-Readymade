import json

from django.core.serializers.json import DjangoJSONEncoder
from django.shortcuts import render
from django.urls import reverse

from apps.categories.selectors import get_category_cards
from apps.core.media import stored_image_url
from apps.core.validators import is_safe_url
from apps.products.selectors import products_payload
from apps.store.models import NewDrop
from apps.wishlist.selectors import get_wishlist_ids


def new_drop_context():
    active_drop = NewDrop.objects.filter(is_active=True).first()
    shop_url = reverse("shop")

    if active_drop:
        return {
            "title": active_drop.title,
            "season": active_drop.season,
            "season_code": active_drop.season_code,
            "description": active_drop.description,
            "features": [feature.strip() for feature in active_drop.features.splitlines() if feature.strip()],
            "badge": active_drop.badge,
            "visual_number": active_drop.visual_number,
            "icon": active_drop.icon,
            "button_text": active_drop.button_text,
            "button_url": active_drop.button_url if active_drop.button_url and is_safe_url(active_drop.button_url) else shop_url,
            "image_url": stored_image_url(active_drop.image, fallback="drops/cap2.jpeg"),
        }

    return {
        "title": "THE BOLD\nCOLLECTION",
        "season": "Summer Season 2025",
        "season_code": "SS 2025",
        "description": (
            "Crafted for those who don't follow trends - they set them. "
            "The Krishna SS25 collection blends streetwear edge with everyday comfort."
        ),
        "features": [
            "Premium breathable fabric",
            "Limited edition colorways",
            "Sizes XS to XXL available",
            "Affordable luxury pricing",
        ],
        "badge": "EXCLUSIVE DROP",
        "visual_number": "25",
        "icon": "F",
        "button_text": "SHOP THE DROP",
        "button_url": shop_url,
        "image_url": stored_image_url(None, fallback="drops/cap2.jpeg"),
    }


def home(request):
    context = {
        "products_json": json.dumps(products_payload(), cls=DjangoJSONEncoder),
        "wishlist_ids_json": json.dumps(get_wishlist_ids(request.user)),
        "categories": get_category_cards(),
        "drop": new_drop_context(),
    }
    return render(request, "pages/home.html", context)


def new_drop(request):
    return render(request, "pages/new_drop.html", {"drop": new_drop_context()})


def gallery(request):
    return render(request, "pages/gallery.html")


def about(request):
    return render(request, "pages/about.html")


def contact(request):
    return render(
        request,
        "pages/info_page.html",
        {
            "page_label": "Get In Touch",
            "page_title": "Contact Us",
            "page_subtitle": "Reach Krishna Readymade for product questions, sizing help, or order support.",
            "sections": [
                {
                    "heading": "Direct Contact",
                    "body": [
                        "Phone: 9842169807 / 9765381026",
                        "WhatsApp: wa.me/9779842169807",
                        "Instagram: @kris_hnareadymade",
                    ],
                },
                {
                    "heading": "Store Location & Hours",
                    "body": [
                        "[Owner confirmation required: insert exact physical store street address, city, and landmark.]",
                        "[Owner confirmation required: insert store opening days and hours.]",
                        "[Owner confirmation required: insert official business support email address.]",
                    ],
                },
            ],
        },
    )


def shipping_policy(request):
    return render(
        request,
        "pages/info_page.html",
        {
            "page_label": "Store Policy",
            "page_title": "Shipping & Delivery Policy",
            "page_subtitle": "How Krishna Readymade processes and delivers orders across Nepal.",
            "sections": [
                {
                    "heading": "Delivery Areas & Fees",
                    "body": [
                        "We accept delivery addresses across all 7 provinces of Nepal.",
                        "[Owner confirmation required: confirm whether delivery is free nationwide or specify exact fees inside/outside valley.]",
                    ],
                },
                {
                    "heading": "Estimated Delivery Times",
                    "body": [
                        "Orders are verified and prepared once received.",
                        "[Owner confirmation required: insert standard delivery timeframes (e.g., inside valley vs outside valley).]",
                    ],
                },
                {
                    "heading": "Payment on Delivery",
                    "body": [
                        "Currently, Cash on Delivery (COD) is the only active payment method. Please keep the exact order total ready at delivery.",
                    ],
                },
            ],
        },
    )


def returns_policy(request):
    return render(
        request,
        "pages/info_page.html",
        {
            "page_label": "Store Policy",
            "page_title": "Return & Exchange Policy",
            "page_subtitle": "Guidelines for requesting size exchanges or returns.",
            "sections": [
                {
                    "heading": "Eligibility Window",
                    "body": [
                        "[Owner confirmation required: specify number of days allowed for returns or size exchanges after delivery.]",
                        "Items generally must be unworn, unwashed, and with original tags intact. [Owner confirmation required: confirm exact conditions.]",
                    ],
                },
                {
                    "heading": "How to Request an Exchange",
                    "body": [
                        "Contact us on WhatsApp (9842169807) or Instagram (@kris_hnareadymade) with your order number (e.g., KR-YYYYMMDD-XXXXXX).",
                        "[Owner confirmation required: clarify who covers return shipping costs for size exchanges vs defective items.]",
                    ],
                },
            ],
        },
    )


def privacy_policy(request):
    return render(
        request,
        "pages/info_page.html",
        {
            "page_label": "Legal",
            "page_title": "Privacy Policy",
            "page_subtitle": "How customer details are collected and used on Krishna Readymade.",
            "sections": [
                {
                    "heading": "Information We Collect",
                    "body": [
                        "When you create an account or place an order, we store your username, optional name/email, Nepal phone number, delivery address, cart items, wishlist items, and order history.",
                    ],
                },
                {
                    "heading": "How We Use Information",
                    "body": [
                        "Your details are used strictly to process orders, arrange delivery, provide on-site order status updates, and respond to support requests.",
                        "[Owner confirmation required: specify data retention period and any third-party delivery couriers receiving customer addresses.]",
                    ],
                },
                {
                    "heading": "Your Controls",
                    "body": [
                        "You can update your profile and saved delivery address anytime from your account page. To request account or data deletion, contact us directly.",
                    ],
                },
            ],
        },
    )


def terms(request):
    return render(
        request,
        "pages/info_page.html",
        {
            "page_label": "Legal",
            "page_title": "Terms & Conditions",
            "page_subtitle": "Terms governing orders and use of the Krishna Readymade website.",
            "sections": [
                {
                    "heading": "Orders & Pricing",
                    "body": [
                        "All prices are listed in NPR and verified on our server when an order is placed.",
                        "Placing a Cash on Delivery order reserves stock subject to availability and final confirmation.",
                    ],
                },
                {
                    "heading": "Cancellations & Changes",
                    "body": [
                        "[Owner confirmation required: specify when customers may cancel or modify an order before dispatch.]",
                        "If an order is cancelled by staff before fulfillment, reserved size stock is automatically restored.",
                    ],
                },
                {
                    "heading": "Updates & Governing Law",
                    "body": [
                        "[Owner confirmation required: insert registered business name, jurisdiction details, and effective date.]",
                    ],
                },
            ],
        },
    )

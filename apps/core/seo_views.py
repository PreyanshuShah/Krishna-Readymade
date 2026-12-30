import logging
from xml.sax.saxutils import escape

from django.db import DatabaseError, connection
from django.http import HttpResponse, JsonResponse
from django.urls import reverse

from apps.store.models import Product

logger = logging.getLogger("apps.core")


def health_check(request):
    """Lightweight liveness/readiness probe for Render and uptime monitors."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        logger.exception("Health check database probe failed.")
        return JsonResponse({"status": "error", "database": "unavailable"}, status=503)

    return JsonResponse({"status": "ok", "database": "ok"})


def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse("sitemap_xml"))
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /admin-products/",
        "Disallow: /dashboard/",
        "Disallow: /api/",
        "Disallow: /cart/",
        "Disallow: /checkout/",
        "Disallow: /orders/",
        "Disallow: /profile/",
        "Disallow: /wishlist/",
        "Disallow: /notifications/",
        f"Sitemap: {sitemap_url}",
        "",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


def sitemap_xml(request):
    static_routes = [
        ("home", "1.0", "daily"),
        ("collection", "0.9", "weekly"),
        ("shop", "0.9", "daily"),
        ("new_drop", "0.8", "weekly"),
        ("gallery", "0.6", "weekly"),
        ("about", "0.6", "monthly"),
        ("contact", "0.6", "monthly"),
        ("shipping_policy", "0.4", "monthly"),
        ("returns_policy", "0.4", "monthly"),
        ("privacy_policy", "0.3", "yearly"),
        ("terms", "0.3", "yearly"),
    ]
    entries = []
    for name, priority, changefreq in static_routes:
        loc = escape(request.build_absolute_uri(reverse(name)))
        entries.append(
            f"  <url><loc>{loc}</loc><changefreq>{changefreq}</changefreq><priority>{priority}</priority></url>"
        )

    for product in Product.objects.filter(is_active=True).only("slug", "updated_at").order_by("-updated_at"):
        loc = escape(request.build_absolute_uri(reverse("product_detail", kwargs={"slug": product.slug})))
        lastmod = product.updated_at.strftime("%Y-%m-%d")
        entries.append(
            f"  <url><loc>{loc}</loc><lastmod>{lastmod}</lastmod><changefreq>weekly</changefreq><priority>0.8</priority></url>"
        )

    xml = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
            *entries,
            "</urlset>",
        ]
    )
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")

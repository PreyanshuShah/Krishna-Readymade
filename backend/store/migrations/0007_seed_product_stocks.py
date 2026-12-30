from django.db import migrations


def seed_product_stocks(apps, schema_editor):
    Product = apps.get_model("store", "Product")
    ProductStock = apps.get_model("store", "ProductStock")

    for product in Product.objects.all():
        default_qty = 0 if "out" in (product.stock_status or "").lower() else 10
        sizes = [s.strip() for s in (product.sizes or "").split(",") if s.strip()]
        for size in sizes:
            ProductStock.objects.get_or_create(
                product=product,
                size=size,
                defaults={"quantity": default_qty},
            )


class Migration(migrations.Migration):
    dependencies = [
        ("store", "0006_product_description_order_orderitem_productstock"),
    ]

    operations = [
        migrations.RunPython(seed_product_stocks, migrations.RunPython.noop),
    ]

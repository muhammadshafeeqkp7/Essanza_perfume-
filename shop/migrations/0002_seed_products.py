import json
from pathlib import Path
from django.db import migrations

def seed(apps, schema_editor):
    Product = apps.get_model("shop", "Product")
    for p in json.load(open(Path(__file__).resolve().parents[2] / "products.json", encoding="utf-8")):
        Product.objects.update_or_create(id=p["id"], defaults={k: p[k] for k in ("name", "group", "cat", "notes", "description", "price", "img", "stock")})

class Migration(migrations.Migration):
    dependencies = [("shop", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]

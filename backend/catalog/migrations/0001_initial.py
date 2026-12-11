import uuid
from decimal import Decimal
import django.core.validators
import django.db.models.deletion
from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = [("tenants", "0001_initial")]
    operations = [
        migrations.CreateModel(name="Category", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("name", models.CharField(max_length=120)),
            ("active", models.BooleanField(default=True)),
            ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="categories", to="tenants.company")),
        ], options={"constraints": [models.UniqueConstraint(fields=("company", "name"), name="catalog_unique_category")]}),
        migrations.CreateModel(name="Product", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("name", models.CharField(max_length=180)),
            ("description", models.TextField(blank=True)),
            ("price", models.DecimalField(decimal_places=2, max_digits=12, validators=[django.core.validators.MinValueValidator(Decimal("0"))])),
            ("image_url", models.URLField(blank=True, max_length=500)),
            ("active", models.BooleanField(default=True)),
            ("category", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="products", to="catalog.category")),
        ], options={"indexes": [models.Index(fields=["category", "active", "name"], name="catalog_product_lookup")], "constraints": [models.CheckConstraint(condition=models.Q(price__gte=0), name="catalog_price_nonnegative")]}),
    ]

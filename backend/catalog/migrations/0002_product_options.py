import uuid
from decimal import Decimal
import django.core.validators
import django.db.models.deletion
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]
    operations = [
        migrations.CreateModel(name="OptionGroup", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("name", models.CharField(max_length=120)),
            ("min_choices", models.PositiveIntegerField(default=0)),
            ("max_choices", models.PositiveIntegerField(default=1)),
            ("active", models.BooleanField(default=True)),
            ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="option_groups", to="catalog.product")),
        ], options={"constraints": [
            models.UniqueConstraint(fields=("product", "name"), name="catalog_unique_group"),
            models.CheckConstraint(condition=models.Q(max_choices__gte=models.F("min_choices")) & models.Q(max_choices__gte=1), name="catalog_group_choice_range"),
        ]}),
        migrations.CreateModel(name="ProductOption", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("name", models.CharField(max_length=120)),
            ("price_delta", models.DecimalField(decimal_places=2, default=Decimal("0"), max_digits=12, validators=[django.core.validators.MinValueValidator(Decimal("0"))])),
            ("active", models.BooleanField(default=True)),
            ("group", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="options", to="catalog.optiongroup")),
        ], options={"constraints": [
            models.UniqueConstraint(fields=("group", "name"), name="catalog_unique_option"),
            models.CheckConstraint(condition=models.Q(price_delta__gte=0), name="catalog_option_price_nonnegative"),
        ]}),
    ]

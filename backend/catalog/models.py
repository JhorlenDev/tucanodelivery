import uuid
from pathlib import Path
from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models
from tenants.models import Company
from .icons import CATEGORY_ICON_CHOICES

def product_image_path(instance, filename):
    extension = Path(filename).suffix.lower()
    return f"products/{instance.category.company_id}/{uuid.uuid4()}{extension}"

class Category(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="categories")
    name = models.CharField(max_length=120)
    icon = models.CharField(max_length=32, choices=CATEGORY_ICON_CHOICES, blank=True, default="")
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["company", "name"], name="catalog_unique_category")]

class Product(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    image_url = models.URLField(max_length=500, blank=True)
    image = models.ImageField(upload_to=product_image_path, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        indexes = [models.Index(fields=["category", "active", "name"], name="catalog_product_lookup")]
        constraints = [models.CheckConstraint(condition=models.Q(price__gte=0), name="catalog_price_nonnegative")]


class OptionGroup(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="option_groups")
    name = models.CharField(max_length=120)
    min_choices = models.PositiveIntegerField(default=0)
    max_choices = models.PositiveIntegerField(default=1)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["product", "name"], name="catalog_unique_group"),
            models.CheckConstraint(condition=models.Q(max_choices__gte=models.F("min_choices")) & models.Q(max_choices__gte=1), name="catalog_group_choice_range"),
        ]

class ProductOption(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey(OptionGroup, on_delete=models.PROTECT, related_name="options")
    name = models.CharField(max_length=120)
    price_delta = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"), validators=[MinValueValidator(Decimal("0"))])
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["group", "name"], name="catalog_unique_option"),
            models.CheckConstraint(condition=models.Q(price_delta__gte=0), name="catalog_option_price_nonnegative"),
        ]

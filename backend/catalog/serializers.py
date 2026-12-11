from rest_framework import serializers
from .models import Category, Product

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "active")

    def validate_name(self, value):
        company = self.context["view"].branch.company
        qs = Category.objects.filter(company=company, name=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Categoria já cadastrada.")
        return value

class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ("id", "category", "name", "description", "price", "image_url", "active")

    def get_fields(self):
        fields = super().get_fields()
        view = self.context.get("view")
        fields["category"].queryset = Category.objects.filter(company=view.branch.company) if view and hasattr(view, "branch") else Category.objects.none()
        return fields

    def validate_category(self, value):
        if not value.active:
            raise serializers.ValidationError("Categoria inativa.")
        return value

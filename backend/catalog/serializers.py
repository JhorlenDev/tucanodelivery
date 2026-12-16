from rest_framework import serializers
from .models import Category, Product
from .icons import CATEGORY_ICON_IDS

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "icon", "active")

    def validate_name(self, value):
        company = self.context["view"].branch.company
        qs = Category.objects.filter(company=company, name=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Categoria já cadastrada.")
        return value

    def validate_icon(self, value):
        if value and value not in CATEGORY_ICON_IDS:
            raise serializers.ValidationError("Ícone de categoria inválido.")
        return value

class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ("id", "category", "name", "description", "price", "image_url", "image", "active")
        extra_kwargs = {"image": {"write_only": True, "required": False}}

    def validate_image(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("A imagem deve ter no máximo 5 MB.")
        if getattr(value, "content_type", "") not in ("image/jpeg", "image/png", "image/webp"):
            raise serializers.ValidationError("Use uma imagem JPG, PNG ou WebP.")
        return value

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.image:
            request = self.context.get("request")
            data["image_url"] = request.build_absolute_uri(instance.image.url) if request else instance.image.url
        return data

    def get_fields(self):
        fields = super().get_fields()
        view = self.context.get("view")
        fields["category"].queryset = Category.objects.filter(company=view.branch.company) if view and hasattr(view, "branch") else Category.objects.none()
        return fields

    def validate_category(self, value):
        if not value.active:
            raise serializers.ValidationError("Categoria inativa.")
        return value


from .models import OptionGroup, ProductOption

class OptionGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = OptionGroup
        fields = ("id", "product", "name", "min_choices", "max_choices", "active")
        # Sem o validador automático: a mensagem de nome repetido vem de validate().
        validators = []

    def get_fields(self):
        fields = super().get_fields()
        view = self.context.get("view")
        fields["product"].queryset = Product.objects.filter(category__company=view.branch.company) if view and hasattr(view, "branch") else Product.objects.none()
        if self.instance is not None:
            fields["product"].read_only = True
        return fields

    def validate(self, attrs):
        minimum = attrs.get("min_choices", getattr(self.instance, "min_choices", 0))
        maximum = attrs.get("max_choices", getattr(self.instance, "max_choices", 1))
        if minimum > maximum or maximum < 1:
            raise serializers.ValidationError("O máximo deve ser pelo menos 1 e não pode ser menor que o mínimo.")
        product = attrs.get("product", getattr(self.instance, "product", None))
        name = attrs.get("name", getattr(self.instance, "name", None))
        qs = OptionGroup.objects.filter(product=product, name=name)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Já existe um grupo com este nome neste produto.")
        return attrs

class ProductOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductOption
        fields = ("id", "group", "name", "price_delta", "active")
        validators = []

    def get_fields(self):
        fields = super().get_fields()
        view = self.context.get("view")
        fields["group"].queryset = OptionGroup.objects.filter(product__category__company=view.branch.company) if view and hasattr(view, "branch") else OptionGroup.objects.none()
        if self.instance is not None:
            fields["group"].read_only = True
        return fields

    def validate(self, attrs):
        group = attrs.get("group", getattr(self.instance, "group", None))
        name = attrs.get("name", getattr(self.instance, "name", None))
        qs = ProductOption.objects.filter(group=group, name=name)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Já existe uma opção com este nome neste grupo.")
        return attrs

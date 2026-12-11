from django.shortcuts import get_object_or_404
from rest_framework import mixins, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.pagination import PageNumberPagination
from tenants.access import accessible_branches, has_branch_role
from tenants.models import Membership
from .models import Category, Product
from .serializers import CategorySerializer, ProductSerializer

class CatalogPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 100

class CatalogViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin,
                     mixins.CreateModelMixin, mixins.UpdateModelMixin,
                     viewsets.GenericViewSet):
    pagination_class = CatalogPagination

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.branch = get_object_or_404(accessible_branches(request.user), pk=kwargs["branch_id"])
        if request.method not in ("GET", "HEAD", "OPTIONS") and not has_branch_role(
            request.user, self.branch.pk, [Membership.Role.OWNER, Membership.Role.MANAGER]
        ):
            raise PermissionDenied("Sem permissão para editar o catálogo.")

class CategoryViewSet(CatalogViewSet):
    serializer_class = CategorySerializer

    def get_queryset(self):
        if not hasattr(self, "branch"):
            return Category.objects.none()
        return Category.objects.filter(company=self.branch.company).order_by("name", "pk")

    def perform_create(self, serializer):
        serializer.save(company=self.branch.company)

class ProductViewSet(CatalogViewSet):
    serializer_class = ProductSerializer

    def get_queryset(self):
        if not hasattr(self, "branch"):
            return Product.objects.none()
        qs = Product.objects.filter(category__company=self.branch.company).select_related("category")
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(name__icontains=search)
        return qs.order_by("name", "pk")


from .models import OptionGroup, ProductOption
from .serializers import OptionGroupSerializer, ProductOptionSerializer

class OptionGroupViewSet(CatalogViewSet):
    serializer_class = OptionGroupSerializer

    def get_queryset(self):
        if not hasattr(self, "branch"):
            return OptionGroup.objects.none()
        qs = OptionGroup.objects.filter(product__category__company=self.branch.company)
        return qs.order_by("name", "pk")

class ProductOptionViewSet(CatalogViewSet):
    serializer_class = ProductOptionSerializer

    def get_queryset(self):
        if not hasattr(self, "branch"):
            return ProductOption.objects.none()
        return ProductOption.objects.filter(group__product__category__company=self.branch.company).order_by("name", "pk")

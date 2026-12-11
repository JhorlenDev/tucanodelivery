from django.urls import path
from .views import CategoryViewSet, ProductViewSet, OptionGroupViewSet, ProductOptionViewSet

urlpatterns = []
for resource, view in [("categories", CategoryViewSet), ("products", ProductViewSet), ("option-groups", OptionGroupViewSet), ("options", ProductOptionViewSet)]:
    urlpatterns += [
        path(f"<uuid:branch_id>/{resource}/", view.as_view({"get": "list", "post": "create"})),
        path(f"<uuid:branch_id>/{resource}/<uuid:pk>/", view.as_view({"get": "retrieve", "patch": "partial_update"})),
    ]

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from tenants.access import accessible_branches, has_branch_role
from tenants.models import Membership
from .models import ServiceTable, Tab, Order
from .serializers import TableSerializer, OpenTabSerializer, TabSerializer, OrderInput, OrderSerializer
from .services import open_tab, create_order, SELL_ROLES

class Pagination(PageNumberPagination):
    page_size = 50
    max_page_size = 100
    page_size_query_param = "page_size"

class BranchMixin:
    pagination_class = Pagination
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.branch = get_object_or_404(accessible_branches(request.user), pk=kwargs["branch_id"])

    def require_roles(self, roles):
        if not has_branch_role(self.request.user, self.branch.pk, roles):
            raise PermissionDenied("Sem permissão.")

class TableList(BranchMixin, generics.ListCreateAPIView):
    serializer_class = TableSerializer
    def get_queryset(self):
        return ServiceTable.objects.filter(branch=self.branch).order_by("name", "pk")

    def perform_create(self, serializer):
        self.require_roles([Membership.Role.OWNER, Membership.Role.MANAGER])
        try:
            with transaction.atomic():
                serializer.save(branch=self.branch)
        except IntegrityError:
            raise ValidationError("Mesa já cadastrada.")

class TabList(BranchMixin, generics.ListCreateAPIView):
    serializer_class = TabSerializer
    def get_queryset(self):
        self.require_roles(SELL_ROLES)
        return Tab.objects.filter(branch=self.branch).order_by("-opened_at", "pk")

    def create(self, request, *args, **kwargs):
        self.require_roles(SELL_ROLES)
        data = OpenTabSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            tab = open_tab(branch=self.branch, user=request.user, **data.validated_data)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        return Response(TabSerializer(tab).data, status=status.HTTP_201_CREATED)

class OrderList(BranchMixin, generics.ListCreateAPIView):
    serializer_class = OrderSerializer
    def get_queryset(self):
        self.require_roles(SELL_ROLES)
        return Order.objects.filter(branch=self.branch).select_related("branch__company", "tab__table").prefetch_related("items").order_by("-created_at", "pk")

    def create(self, request, *args, **kwargs):
        self.require_roles(SELL_ROLES)
        data = OrderInput(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            order, created = create_order(branch=self.branch, user=request.user, **data.validated_data)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

class OrderDetail(BranchMixin, generics.RetrieveAPIView):
    serializer_class = OrderSerializer
    def get_queryset(self):
        self.require_roles(SELL_ROLES)
        return Order.objects.filter(branch=self.branch).select_related("branch__company", "tab__table").prefetch_related("items")

# Production queue is independent of payment and sales permissions.
PRODUCTION_ROLES = [Membership.Role.OWNER, Membership.Role.MANAGER, Membership.Role.KITCHEN]

class ProductionQueue(BranchMixin, generics.ListAPIView):
    serializer_class = OrderSerializer

    def get_queryset(self):
        self.require_roles(PRODUCTION_ROLES)
        return Order.objects.filter(
            branch=self.branch,
            production_status__in=[Order.Production.PENDING, Order.Production.PREPARING, Order.Production.READY],
        ).select_related("branch__company", "tab__table").prefetch_related("items").order_by("created_at", "pk")

class ProductionStatus(BranchMixin, generics.GenericAPIView):
    serializer_class = OrderSerializer

    @transaction.atomic
    def patch(self, request, *args, **kwargs):
        self.require_roles(PRODUCTION_ROLES)
        order = get_object_or_404(Order.objects.select_for_update(), branch=self.branch, pk=kwargs["pk"])
        target = request.data.get("production_status")
        transitions = {
            Order.Production.PENDING: Order.Production.PREPARING,
            Order.Production.PREPARING: Order.Production.READY,
        }
        if not isinstance(target, str) or target not in (Order.Production.PREPARING, Order.Production.READY):
            raise ValidationError({"production_status": "Estado de preparo inválido."})
        if target != order.production_status:
            if transitions.get(order.production_status) != target:
                raise ValidationError({"production_status": "Transição de preparo inválida."})
            order.production_status = target
            order.save(update_fields=["production_status"])
        return Response(self.get_serializer(order).data)

class OrderComplete(BranchMixin, generics.GenericAPIView):
    serializer_class = OrderSerializer

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        self.require_roles(SELL_ROLES)
        order = get_object_or_404(Order.objects.select_for_update(), branch=self.branch, pk=kwargs["pk"])
        if order.production_status == Order.Production.COMPLETED:
            return Response(self.get_serializer(order).data)
        if order.production_status != Order.Production.READY:
            raise ValidationError("Somente pedidos prontos podem ser concluídos.")
        order.production_status = Order.Production.COMPLETED
        order.save(update_fields=["production_status"])
        return Response(self.get_serializer(order).data)

from datetime import timedelta
from django.core.exceptions import ValidationError as DjangoValidationError, PermissionDenied as DjangoPermissionDenied
from django.db import IntegrityError, models, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from tenants.access import accessible_branches, has_branch_role
from tenants.models import Membership
from .models import ServiceTable, Tab, Order
from .serializers import TableSerializer, PointUpdate, OpenTabSerializer, TabSerializer, OrderInput, OrderSerializer, CancelInput
from .services import open_tab, create_order, cancel_order, update_table, MANAGEMENT_ROLES, SELL_ROLES
from .search import search_orders

# Pedidos que ainda dependem de alguma ação.
OPEN_STATES = [Order.Production.PENDING, Order.Production.PREPARING, Order.Production.READY]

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
        open_tabs = Tab.objects.filter(table=models.OuterRef("pk"), status=Tab.Status.OPEN)
        return ServiceTable.objects.filter(branch=self.branch).annotate(in_use=models.Exists(open_tabs)).order_by("name", "pk")

    def perform_create(self, serializer):
        self.require_roles([Membership.Role.OWNER, Membership.Role.MANAGER])
        try:
            with transaction.atomic():
                serializer.save(branch=self.branch)
        except IntegrityError:
            raise ValidationError("Mesa já cadastrada.")

class TableDetail(BranchMixin, generics.GenericAPIView):
    def patch(self, request, *args, **kwargs):
        self.require_roles(MANAGEMENT_ROLES)
        table = get_object_or_404(ServiceTable, branch=self.branch, pk=kwargs["pk"])
        data = PointUpdate(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        try:
            table = update_table(branch=self.branch, user=request.user, table_id=table.pk, **data.validated_data)
        except IntegrityError:
            raise ValidationError("Já existe uma mesa com esse nome.")
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        return Response(TableSerializer(table).data)

class TabList(BranchMixin, generics.ListCreateAPIView):
    serializer_class = TabSerializer
    def get_queryset(self):
        self.require_roles(SELL_ROLES)
        queryset = Tab.objects.filter(branch=self.branch)
        state = self.request.query_params.get("status")
        if state:
            if state not in Tab.Status.values:
                raise ValidationError({"status": "Situação inválida."})
            queryset = queryset.filter(status=state)
        return queryset.order_by("-opened_at", "pk")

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
        queryset = Order.objects.filter(branch=self.branch).select_related("created_by", "completed_by", "cancelled_by", "branch__company", "tab__table").prefetch_related("items")
        params = self.request.query_params
        state = params.get("status")
        if state:
            if state != "open" and state not in Order.Production.values:
                raise ValidationError({"status": "Situação inválida."})
            queryset = queryset.filter(production_status__in=OPEN_STATES if state == "open" else [state])
        queryset = search_orders(queryset, params.get("search", ""))
        ordering = ["-created_at", "pk"]
        if params.get("ordering") == "open_first":
            ordering.insert(0, models.Case(models.When(production_status__in=OPEN_STATES, then=0), default=1, output_field=models.IntegerField()))
        return queryset.order_by(*ordering)

    def create(self, request, *args, **kwargs):
        self.require_roles(SELL_ROLES)
        data = OrderInput(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            order, created = create_order(branch=self.branch, user=request.user, **data.validated_data)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

class OrderSummary(BranchMixin, generics.GenericAPIView):
    """Quantidade de pedidos por situação, para os contadores da tela."""

    def get(self, request, *args, **kwargs):
        self.require_roles(SELL_ROLES)
        rows = Order.objects.filter(branch=self.branch).values("production_status").annotate(total=models.Count("pk"))
        counts = dict.fromkeys(Order.Production.values, 0)
        counts.update({row["production_status"]: row["total"] for row in rows})
        return Response({**counts, "open": sum(counts[state] for state in OPEN_STATES), "all": sum(counts.values())})

class OrderDetail(BranchMixin, generics.RetrieveAPIView):
    serializer_class = OrderSerializer
    def get_queryset(self):
        self.require_roles(SELL_ROLES)
        return Order.objects.filter(branch=self.branch).select_related("created_by", "completed_by", "cancelled_by", "branch__company", "tab__table").prefetch_related("items")

# Production queue is independent of payment and sales permissions.
PRODUCTION_ROLES = [Membership.Role.OWNER, Membership.Role.MANAGER, Membership.Role.KITCHEN]
# Tempo em que um pedido cancelado continua avisando na cozinha.
CANCELLED_NOTICE = timedelta(minutes=15)

class ProductionQueue(BranchMixin, generics.ListAPIView):
    serializer_class = OrderSerializer

    def get_queryset(self):
        self.require_roles(PRODUCTION_ROLES)
        if self.request.query_params.get("cancelled") == "1":
            # O que já saiu para entrega não está mais com a cozinha.
            return Order.objects.filter(
                branch=self.branch, production_status=Order.Production.CANCELLED,
                dispatched_at__isnull=True, cancelled_at__gte=timezone.now() - CANCELLED_NOTICE,
            ).select_related("created_by", "completed_by", "cancelled_by", "branch__company", "tab__table").prefetch_related("items").order_by("-cancelled_at", "pk")
        if self.request.query_params.get("history") == "1":
            queryset = Order.objects.filter(branch=self.branch, production_status=Order.Production.COMPLETED)
            start_value = self.request.query_params.get("completed_from")
            end_value = self.request.query_params.get("completed_to")
            if start_value or end_value:
                if not start_value or not end_value:
                    raise ValidationError({"date": "Informe o início e o fim do dia."})
                start, end = parse_datetime(start_value), parse_datetime(end_value)
                if not start or not end or not timezone.is_aware(start) or not timezone.is_aware(end) or end <= start or end - start > timedelta(days=2):
                    raise ValidationError({"date": "Período de finalização inválido."})
                queryset = queryset.filter(completed_at__gte=start, completed_at__lt=end)
            return queryset.select_related("created_by", "completed_by", "cancelled_by", "branch__company", "tab__table").prefetch_related("items").order_by(models.F("completed_at").desc(nulls_last=True), "-created_at", "pk")[:100]
        return Order.objects.filter(
            branch=self.branch,
            dispatched_at__isnull=True,
            production_status__in=[Order.Production.PENDING, Order.Production.PREPARING, Order.Production.READY],
        ).select_related("created_by", "completed_by", "cancelled_by", "branch__company", "tab__table").prefetch_related("items").order_by("created_at", "pk")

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
        if order.production_status == Order.Production.CANCELLED:
            raise ValidationError({"production_status": "Este pedido foi cancelado. Não preparar."})
        if target != order.production_status:
            if transitions.get(order.production_status) != target:
                raise ValidationError({"production_status": "Transição de preparo inválida."})
            order.production_status = target
            timestamp_field = "preparation_started_at" if target == Order.Production.PREPARING else "ready_at"
            setattr(order, timestamp_field, timezone.now())
            order.save(update_fields=["production_status", timestamp_field])
        return Response(self.get_serializer(order).data)

class OrderDispatch(BranchMixin, generics.GenericAPIView):
    serializer_class = OrderSerializer

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        self.require_roles(SELL_ROLES)
        order = get_object_or_404(Order.objects.select_for_update(), branch=self.branch, pk=kwargs["pk"])
        if order.modality != Order.Modality.DELIVERY:
            raise ValidationError("Somente pedidos de entrega podem sair para entrega.")
        if order.production_status != Order.Production.READY:
            raise ValidationError("O pedido precisa estar pronto para sair para entrega.")
        if not order.dispatched_at:
            order.dispatched_at = timezone.now()
            order.save(update_fields=["dispatched_at"])
        return Response(self.get_serializer(order).data)

class OrderComplete(BranchMixin, generics.GenericAPIView):
    serializer_class = OrderSerializer

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        self.require_roles(SELL_ROLES)
        order = get_object_or_404(Order.objects.select_for_update(), branch=self.branch, pk=kwargs["pk"])
        if order.production_status == Order.Production.COMPLETED:
            return Response(self.get_serializer(order).data)
        if order.production_status == Order.Production.CANCELLED:
            raise ValidationError("Este pedido foi cancelado.")
        if order.production_status != Order.Production.READY:
            raise ValidationError("Somente pedidos prontos podem ser concluídos.")
        recipient = request.data.get("recipient", "")
        if not isinstance(recipient, str) or len(recipient.strip()) > 120:
            raise ValidationError({"recipient": "Informe um nome com até 120 caracteres."})
        order.production_status = Order.Production.COMPLETED
        order.completed_at = timezone.now()
        order.completed_by = request.user
        order.completion_recipient = recipient.strip()
        order.save(update_fields=["production_status", "completed_at", "completed_by", "completion_recipient"])
        return Response(self.get_serializer(order).data)

class OrderCancel(BranchMixin, generics.GenericAPIView):
    serializer_class = OrderSerializer

    def post(self, request, *args, **kwargs):
        self.require_roles(SELL_ROLES)
        get_object_or_404(Order, branch=self.branch, pk=kwargs["pk"])
        data = CancelInput(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            order = cancel_order(branch=self.branch, user=request.user, order_id=kwargs["pk"], **data.validated_data)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc))
        return Response(self.get_serializer(order).data)

from decimal import Decimal
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from tenants.models import Branch
from rest_framework import generics, serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from .models import Payment, Tab, Order
from .services import PAYMENT_ROLES, record_payment, payment_balance, close_tab
from .views import BranchMixin


class PaymentInput(serializers.Serializer):
    key = serializers.UUIDField()
    method = serializers.ChoiceField(choices=Payment.Method.choices)
    amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal("0.01"))
    tab_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    order_id = serializers.UUIDField(required=False, allow_null=True, default=None)

    cash_session_id = serializers.UUIDField(required=False, allow_null=True, default=None)

    def validate(self, attrs):
        if (attrs["tab_id"] is None) == (attrs["order_id"] is None):
            raise serializers.ValidationError("Informe apenas uma comanda ou pedido.")
        return attrs


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ("id", "tab", "order", "cash_session", "method", "amount", "idempotency_key", "recorded_by", "created_at")
        read_only_fields = fields


def balance_data(target):
    return {key: format(value, ".2f") for key, value in payment_balance(target).items()}


class PaymentList(BranchMixin, generics.ListCreateAPIView):
    serializer_class = PaymentSerializer

    def get_queryset(self):
        self.require_roles(PAYMENT_ROLES)
        queryset = Payment.objects.filter(branch=self.branch)
        for field in ("tab", "order", "cash_session"):
            value = self.request.query_params.get(field)
            if value is not None:
                value = serializers.UUIDField().run_validation(value)
                queryset = queryset.filter(**{field + "_id": value})
        return queryset.order_by("-created_at", "pk")

    def create(self, request, *args, **kwargs):
        self.require_roles(PAYMENT_ROLES)
        data = PaymentInput(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            payment, created = record_payment(branch=self.branch, user=request.user, **data.validated_data)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        return Response(self.get_serializer(payment).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class BalanceDetail(BranchMixin, generics.GenericAPIView):
    @transaction.atomic
    def get(self, request, *args, **kwargs):
        self.require_roles(PAYMENT_ROLES)
        Branch.objects.select_for_update().get(pk=self.branch.pk)
        if kwargs["target"] == "tab":
            target = get_object_or_404(Tab, branch=self.branch, pk=kwargs["pk"])
        elif kwargs["target"] == "order":
            target = get_object_or_404(Order, branch=self.branch, pk=kwargs["pk"], tab__isnull=True)
        else:
            from rest_framework.exceptions import NotFound
            raise NotFound()
        return Response(balance_data(target))


class TabClose(BranchMixin, generics.GenericAPIView):
    @transaction.atomic
    def post(self, request, *args, **kwargs):
        self.require_roles(PAYMENT_ROLES)
        get_object_or_404(Tab, branch=self.branch, pk=kwargs["pk"])
        try:
            tab = close_tab(branch=self.branch, user=request.user, tab_id=kwargs["pk"])
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)
        return Response({"id": str(tab.pk), "status": tab.status, **balance_data(tab)})

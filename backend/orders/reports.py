"""Relatório de vendas de um período, em geral um dia.

Vendido e recebido são contas diferentes: a venda entra pela data do pedido e o
dinheiro pela data do pagamento ou do estorno.
"""
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Sum
from rest_framework import generics, serializers
from rest_framework.response import Response

from tenants.models import Membership
from tenants.serializers import display_name

from .models import Order, OrderItem, Payment, PaymentReversal
from .views import BranchMixin

CENTS = Decimal("0.01")
ZERO = Decimal("0.00")
MAX_PERIOD = timedelta(days=31)
TOP_PRODUCTS = 10


class PeriodSerializer(serializers.Serializer):
    """O navegador informa o começo e o fim do dia no seu fuso."""

    start = serializers.DateTimeField()
    end = serializers.DateTimeField()

    def validate(self, attrs):
        if not timedelta(0) < attrs["end"] - attrs["start"] <= MAX_PERIOD:
            raise serializers.ValidationError("Período inválido: informe no máximo 31 dias.")
        return attrs


def money(value):
    return f"{value:.2f}"


def line_total(quantity, unit_price):
    # Mesmo arredondamento de order_total, para os números baterem com os pedidos.
    return (quantity * unit_price).quantize(CENTS, rounding=ROUND_HALF_UP)


def sales_and_products(orders):
    total, products = ZERO, {}
    items = OrderItem.objects.filter(order__in=orders).order_by("order__created_at")
    for product_id, name, quantity, unit_price in items.values_list("product_id", "product_name", "quantity", "unit_price"):
        value = line_total(quantity, unit_price)
        total += value
        entry = products.setdefault(product_id, {"quantity": Decimal("0"), "total": ZERO})
        # Vale o nome mais recente, caso o produto tenha sido renomeado no período.
        entry["name"] = name
        entry["quantity"] += quantity
        entry["total"] += value
    count = orders.count()
    average = (total / count).quantize(CENTS, rounding=ROUND_HALF_UP) if count else ZERO
    ranking = sorted(products.values(), key=lambda item: (-item["quantity"], -item["total"], item["name"]))
    return (
        {"orders": count, "total": money(total), "average": money(average)},
        [{"name": item["name"], "quantity": f'{item["quantity"]:.3f}', "total": money(item["total"])} for item in ranking[:TOP_PRODUCTS]],
    )


def received_by_method(payments, reversals):
    received = {row["method"]: row["total"] for row in payments.values("method").annotate(total=Sum("amount"))}
    reversed_ = {row["payment__method"]: row["total"] for row in reversals.values("payment__method").annotate(total=Sum("amount"))}
    methods = [
        {"method": method, "received": money(received.get(method, ZERO)), "reversed": money(reversed_.get(method, ZERO)),
         "net": money(received.get(method, ZERO) - reversed_.get(method, ZERO))}
        for method in Payment.Method.values if method in received or method in reversed_
    ]
    total_received, total_reversed = sum(received.values(), ZERO), sum(reversed_.values(), ZERO)
    return {"methods": methods, "received": money(total_received), "reversed": money(total_reversed), "net": money(total_received - total_reversed)}


def cancellations(orders):
    entries, total = [], ZERO
    for order in orders.select_related("cancelled_by").prefetch_related("items").order_by("cancelled_at"):
        value = sum((line_total(item.quantity, item.unit_price) for item in order.items.all()), ZERO)
        total += value
        entries.append({
            "id": str(order.pk), "number": order.number, "total": money(value), "reason": order.cancellation_reason,
            "cancelled_at": order.cancelled_at, "cancelled_by_name": display_name(order.cancelled_by) if order.cancelled_by else "",
        })
    return {"count": len(entries), "total": money(total), "items": entries}


class SalesReport(BranchMixin, generics.GenericAPIView):
    def get(self, request, *args, **kwargs):
        self.require_roles([Membership.Role.OWNER, Membership.Role.MANAGER])
        period = PeriodSerializer(data=request.query_params)
        period.is_valid(raise_exception=True)
        start, end = period.validated_data["start"], period.validated_data["end"]
        created = {"created_at__gte": start, "created_at__lt": end}

        orders = Order.objects.filter(branch=self.branch, **created).exclude(production_status=Order.Production.CANCELLED)
        payments = Payment.objects.filter(branch=self.branch, **created)
        reversals = PaymentReversal.objects.filter(payment__branch=self.branch, **created)
        cancelled = Order.objects.filter(
            branch=self.branch, production_status=Order.Production.CANCELLED,
            cancelled_at__gte=start, cancelled_at__lt=end,
        )
        sales, products = sales_and_products(orders)
        return Response({
            "sales": sales,
            "products": products,
            "payments": received_by_method(payments, reversals),
            "cancellations": cancellations(cancelled),
            "reversals": [
                {"amount": money(item.amount), "method": item.payment.method, "reason": item.reason,
                 "created_at": item.created_at, "recorded_by_name": display_name(item.recorded_by)}
                for item in reversals.select_related("payment", "recorded_by").order_by("created_at")
            ],
        })

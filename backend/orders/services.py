from django.db import models
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError, PermissionDenied
from tenants.access import has_branch_role
from tenants.models import Branch, Membership
from catalog.models import Product, OptionGroup, ProductOption
from .models import ServiceTable, Tab, Order, OrderItem, Payment, PaymentReversal

SELL_ROLES = [Membership.Role.OWNER, Membership.Role.MANAGER, Membership.Role.ATTENDANT, Membership.Role.CASHIER]

def authorize(branch, user):
    if not has_branch_role(user, branch.pk, SELL_ROLES):
        raise PermissionDenied("Sem permissão para registrar vendas.")

@transaction.atomic
def open_tab(*, branch, user, table_id=None, label=""):
    authorize(branch, user)
    Branch.objects.select_for_update().get(pk=branch.pk)
    table = None
    if table_id:
        table = ServiceTable.objects.filter(branch=branch, pk=table_id, active=True).first()
        if table is None:
            raise ValidationError("Mesa indisponível.")
    return Tab.objects.create(branch=branch, table=table, label=label, opened_by=user)

def apply_point_changes(point, name, active):
    """Renomeia ou (des)ativa uma mesa ou um terminal. Nada é apagado."""
    fields = []
    if name is not None:
        point.name = name
        fields.append("name")
    if active is not None:
        point.active = active
        fields.append("active")
    if fields:
        point.save(update_fields=fields)
    return point

@transaction.atomic
def update_table(*, branch, user, table_id, name=None, active=None):
    if not has_branch_role(user, branch.pk, [Membership.Role.OWNER, Membership.Role.MANAGER]):
        raise PermissionDenied("Sem permissão.")
    # O mesmo bloqueio usado ao abrir conta, para não desativar a mesa no meio de um pedido.
    Branch.objects.select_for_update().get(pk=branch.pk)
    table = ServiceTable.objects.select_for_update().filter(branch=branch, pk=table_id).first()
    if table is None:
        raise ValidationError("Mesa indisponível.")
    if active is False and Tab.objects.filter(table=table, status=Tab.Status.OPEN).exists():
        raise ValidationError("Esta mesa tem conta aberta. Encerre a conta antes de desativar.")
    return apply_point_changes(table, name, active)

def price_item(branch, data):
    product = Product.objects.filter(pk=data["product"], category__company=branch.company, active=True, category__active=True).first()
    if product is None:
        raise ValidationError("Produto indisponível.")
    quantity = data["quantity"]
    if not isinstance(quantity, Decimal) or not quantity.is_finite() or quantity <= 0 or quantity > Decimal("999999999.999") or quantity != quantity.quantize(Decimal("0.001")):
        raise ValidationError("Quantidade inválida.")
    ids = data.get("options", [])
    if len(ids) != len(set(ids)):
        raise ValidationError("Opções repetidas.")
    groups = list(OptionGroup.objects.filter(product=product, active=True))
    choices = list(ProductOption.objects.filter(pk__in=ids, group__in=groups, active=True).select_related("group"))
    if len(choices) != len(ids):
        raise ValidationError("Opção indisponível.")
    for group in groups:
        count = sum(choice.group_id == group.pk for choice in choices)
        if not group.min_choices <= count <= group.max_choices:
            raise ValidationError("Limites de seleção inválidos.")
    price = product.price + sum((choice.price_delta for choice in choices), Decimal("0"))
    if price > Decimal("9999999999.99"):
        raise ValidationError("Preço excede o limite.")
    snapshot = [{"id": str(c.pk), "name": c.name, "group": c.group.name, "price_delta": str(c.price_delta)} for c in choices]
    return OrderItem(product=product, product_name=product.name, quantity=quantity, unit_price=price, note=data.get("note", ""), options_snapshot=snapshot)

@transaction.atomic
def create_order(*, branch, user, key, channel, modality, items, tab_id=None, table_id=None):
    authorize(branch, user)
    # Serialize creation for this branch until a finer-grained key lock is introduced.
    Branch.objects.select_for_update().get(pk=branch.pk)
    payload = {"actor": str(user.pk), "channel": channel, "modality": modality, "tab": tab_id, "items": items}
    if table_id is not None:
        payload["table"] = table_id
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
    existing = Order.objects.filter(branch=branch, idempotency_key=key).first()
    if existing:
        if existing.request_hash != digest:
            raise ValidationError("Chave de pedido reutilizada com dados diferentes.")
        return existing, False
    if channel not in (Order.Channel.CASHIER, Order.Channel.ATTENDANT) or modality not in Order.Modality.values:
        raise ValidationError("Canal ou modalidade inválidos.")
    if not items or len(items) > 100:
        raise ValidationError("Pedido deve ter entre 1 e 100 itens.")
    if table_id is not None:
        if tab_id is not None or modality != Order.Modality.TABLE:
            raise ValidationError("Informe a mesa apenas para atendimento em mesa, sem outra conta selecionada.")
        table = ServiceTable.objects.select_for_update().filter(pk=table_id, branch=branch, active=True).first()
        if table is None:
            raise ValidationError("Mesa indisponível.")
        open_tabs = list(Tab.objects.select_for_update().filter(branch=branch, table=table, status=Tab.Status.OPEN)[:2])
        if len(open_tabs) > 1:
            raise ValidationError("Esta mesa possui mais de uma conta aberta. Selecione a conta desejada.")
        tab = open_tabs[0] if open_tabs else Tab.objects.create(branch=branch, table=table, opened_by=user)
        tab_id = tab.pk
    tab = None
    if tab_id:
        tab = Tab.objects.select_for_update().filter(branch=branch, pk=tab_id, status=Tab.Status.OPEN).first()
        if tab is None:
            raise ValidationError("Comanda indisponível.")
    if modality == Order.Modality.TABLE and (tab is None or tab.table_id is None):
        raise ValidationError("Atendimento na mesa requer comanda vinculada à mesa.")
    lines = [price_item(branch, item) for item in items]
    number = (Order.objects.filter(branch=branch).aggregate(max_number=models.Max("number"))["max_number"] or 0) + 1
    order = Order.objects.create(branch=branch, number=number, tab=tab, channel=channel, modality=modality, created_by=user, idempotency_key=key, request_hash=digest)
    for line in lines:
        line.order = order
    OrderItem.objects.bulk_create(lines)
    return order, True

def order_total(order):
    return sum(((line.quantity * line.unit_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) for line in order.items.all()), Decimal("0.00"))

PAYMENT_ROLES = [Membership.Role.OWNER, Membership.Role.MANAGER, Membership.Role.CASHIER]

def payment_authorize(branch, user):
    if not has_branch_role(user, branch.pk, PAYMENT_ROLES):
        raise PermissionDenied("Sem permissão financeira.")

def paid_amount(payment):
    """Valor do pagamento que ainda não foi estornado."""
    return payment.amount - sum((r.amount for r in payment.reversals.all()), Decimal("0.00"))

def payment_balance(target):
    orders = target.orders.exclude(production_status=Order.Production.CANCELLED).prefetch_related("items") if isinstance(target, Tab) else [target]
    total = sum((order_total(o) for o in orders if o.production_status != Order.Production.CANCELLED), Decimal("0.00"))
    paid = sum((paid_amount(p) for p in target.payments.prefetch_related("reversals")), Decimal("0.00"))
    return {"total": total, "paid": paid, "balance": total - paid}

@transaction.atomic
def record_payment(*, branch, user, key, method, amount, tab_id=None, order_id=None, cash_session_id=None):
    payment_authorize(branch, user)
    if (tab_id is None) == (order_id is None):
        raise ValidationError("Informe apenas uma comanda ou pedido.")
    if method not in Payment.Method.values or not isinstance(amount, Decimal) or not amount.is_finite() or not Decimal("0") < amount <= Decimal("9999999999999999.99") or amount != amount.quantize(Decimal("0.01")):
        raise ValidationError("Pagamento inválido.")
    Branch.objects.select_for_update().get(pk=branch.pk)
    existing = Payment.objects.filter(branch=branch, idempotency_key=key).first()
    if existing:
        if (existing.tab_id, existing.order_id, existing.method, existing.amount, existing.recorded_by_id, existing.cash_session_id) != (tab_id, order_id, method, amount, user.pk, cash_session_id):
            raise ValidationError("Chave de pagamento reutilizada com dados diferentes.")
        return existing, False
    if cash_session_id is not None:
        from .cash_services import locked_session, authorize_session
        session = locked_session(branch, cash_session_id)
        authorize_session(branch, user, session)
        if session.closed_at is not None or not session.terminal.active:
            raise ValidationError("Sessão de caixa indisponível.")
    elif method == Payment.Method.CASH:
        raise ValidationError("Pagamento em dinheiro exige um caixa aberto.")
    if tab_id is not None:
        target = Tab.objects.select_for_update().filter(branch=branch, pk=tab_id, status=Tab.Status.OPEN).first()
    else:
        target = Order.objects.select_for_update().filter(branch=branch, pk=order_id, tab__isnull=True).exclude(production_status=Order.Production.CANCELLED).first()
    if target is None:
        raise ValidationError("Comanda ou pedido indisponível para pagamento.")
    if amount > payment_balance(target)["balance"]:
        raise ValidationError("Pagamento excede o saldo.")
    return Payment.objects.create(branch=branch, tab_id=tab_id, order_id=order_id, cash_session_id=cash_session_id, method=method, amount=amount, idempotency_key=key, recorded_by=user), True

@transaction.atomic
def close_tab(*, branch, user, tab_id):
    payment_authorize(branch, user)
    Branch.objects.select_for_update().get(pk=branch.pk)
    tab = Tab.objects.select_for_update().filter(branch=branch, pk=tab_id).first()
    if tab is None:
        raise ValidationError("Comanda indisponível.")
    if tab.status == Tab.Status.CLOSED:
        return tab
    if tab.status != Tab.Status.OPEN:
        raise ValidationError("Comanda não está aberta.")
    if tab.orders.exclude(production_status__in=[Order.Production.COMPLETED, Order.Production.CANCELLED]).exists():
        raise ValidationError("Existem pedidos não concluídos.")
    if payment_balance(tab)["balance"] != Decimal("0.00"):
        raise ValidationError("Comanda com saldo pendente.")
    tab.status = Tab.Status.CLOSED
    tab.save(update_fields=["status"])
    return tab

# Cancelar pedido em preparo e devolver dinheiro são decisões da gestão.
MANAGEMENT_ROLES = [Membership.Role.OWNER, Membership.Role.MANAGER]

def clean_reason(reason):
    reason = reason.strip() if isinstance(reason, str) else ""
    if not reason or len(reason) > 250:
        raise ValidationError("Informe o motivo com até 250 caracteres.")
    return reason

@transaction.atomic
def cancel_order(*, branch, user, order_id, reason):
    authorize(branch, user)
    Branch.objects.select_for_update().get(pk=branch.pk)
    order = Order.objects.select_for_update().filter(branch=branch, pk=order_id).first()
    if order is None:
        raise ValidationError("Pedido indisponível.")
    if order.production_status == Order.Production.CANCELLED:
        return order
    if order.production_status == Order.Production.COMPLETED:
        raise ValidationError("Pedido já entregue não pode ser cancelado.")
    if order.production_status != Order.Production.PENDING and not has_branch_role(user, branch.pk, MANAGEMENT_ROLES):
        raise PermissionDenied("Pedido em preparo ou pronto só pode ser cancelado por gerente ou proprietário.")
    reason = clean_reason(reason)
    if order.tab_id is None:
        if payment_balance(order)["paid"] > 0:
            raise ValidationError("Este pedido já tem pagamento. Registre o estorno antes de cancelar.")
    else:
        # Na comanda o pagamento é da conta: só impede o que passaria a sobrar.
        account = payment_balance(Tab.objects.select_for_update().get(pk=order.tab_id))
        excess = account["paid"] - (account["total"] - order_total(order))
        if excess > 0:
            value = f"R$ {excess:.2f}".replace(".", ",")
            raise ValidationError(f"Sem este pedido, a conta ficaria com {value} recebidos a mais. Registre o estorno antes de cancelar.")
    order.production_status = Order.Production.CANCELLED
    order.cancelled_at = timezone.now()
    order.cancelled_by = user
    order.cancellation_reason = reason
    order.save(update_fields=["production_status", "cancelled_at", "cancelled_by", "cancellation_reason"])
    return order

@transaction.atomic
def reverse_payment(*, branch, user, payment_id, amount, reason, key, cash_session_id=None):
    from .cash_services import cash_expected, locked_session, validate_amount
    if not has_branch_role(user, branch.pk, MANAGEMENT_ROLES):
        raise PermissionDenied("Somente gerente ou proprietário podem registrar estorno.")
    validate_amount(amount, positive=True)
    reason = clean_reason(reason)
    Branch.objects.select_for_update().get(pk=branch.pk)
    payment = Payment.objects.select_for_update().filter(branch=branch, pk=payment_id).first()
    if payment is None:
        raise ValidationError("Pagamento indisponível.")
    existing = payment.reversals.filter(idempotency_key=key).first()
    if existing:
        if (existing.amount, existing.reason, existing.recorded_by_id, existing.cash_session_id) != (amount, reason, user.pk, cash_session_id):
            raise ValidationError("Chave de estorno reutilizada com dados diferentes.")
        return existing, False
    if payment.tab_id and payment.tab.status != Tab.Status.OPEN:
        raise ValidationError("A conta já foi encerrada; o estorno não está disponível.")
    if amount > paid_amount(payment):
        raise ValidationError("O estorno é maior que o valor ainda não estornado deste pagamento.")
    session = None
    if cash_session_id is not None:
        session = locked_session(branch, cash_session_id)
        if session.closed_at is not None or not session.terminal.active:
            raise ValidationError("Sessão de caixa indisponível.")
    if payment.method == Payment.Method.CASH:
        if session is None:
            raise ValidationError("Estorno em dinheiro exige um caixa aberto.")
        if amount > cash_expected(session):
            raise ValidationError("Não há dinheiro suficiente neste caixa para o estorno.")
    return PaymentReversal.objects.create(payment=payment, cash_session=session, amount=amount, reason=reason, recorded_by=user, idempotency_key=key), True

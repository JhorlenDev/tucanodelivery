from django.db import models
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.core.exceptions import ValidationError, PermissionDenied
from tenants.access import has_branch_role
from tenants.models import Branch, Membership
from catalog.models import Product, OptionGroup, ProductOption
from .models import ServiceTable, Tab, Order, OrderItem, Payment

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

def payment_balance(target):
    orders = target.orders.exclude(production_status=Order.Production.CANCELLED).prefetch_related("items") if isinstance(target, Tab) else [target]
    total = sum((order_total(o) for o in orders if o.production_status != Order.Production.CANCELLED), Decimal("0.00"))
    paid = sum((p.amount for p in target.payments.all()), Decimal("0.00"))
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

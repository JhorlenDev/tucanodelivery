import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.core.exceptions import ValidationError, PermissionDenied
from tenants.access import has_branch_role
from tenants.models import Branch, Membership
from catalog.models import Product, OptionGroup, ProductOption
from .models import ServiceTable, Tab, Order, OrderItem

SELL_ROLES = [Membership.Role.OWNER, Membership.Role.MANAGER, Membership.Role.ATTENDANT, Membership.Role.CASHIER]

def authorize(branch, user):
    if not has_branch_role(user, branch.pk, SELL_ROLES):
        raise PermissionDenied("Sem permissão para registrar vendas.")

@transaction.atomic
def open_tab(*, branch, user, table_id=None, label=""):
    authorize(branch, user)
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
def create_order(*, branch, user, key, channel, modality, items, tab_id=None):
    authorize(branch, user)
    # Serialize creation for this branch until a finer-grained key lock is introduced.
    Branch.objects.select_for_update().get(pk=branch.pk)
    digest = hashlib.sha256(json.dumps({"actor": str(user.pk), "channel": channel, "modality": modality, "tab": tab_id, "items": items}, sort_keys=True, default=str).encode()).hexdigest()
    existing = Order.objects.filter(branch=branch, idempotency_key=key).first()
    if existing:
        if existing.request_hash != digest:
            raise ValidationError("Chave de pedido reutilizada com dados diferentes.")
        return existing, False
    if channel not in (Order.Channel.CASHIER, Order.Channel.ATTENDANT) or modality not in Order.Modality.values:
        raise ValidationError("Canal ou modalidade inválidos.")
    if not items or len(items) > 100:
        raise ValidationError("Pedido deve ter entre 1 e 100 itens.")
    tab = None
    if tab_id:
        tab = Tab.objects.select_for_update().filter(branch=branch, pk=tab_id, status=Tab.Status.OPEN).first()
        if tab is None:
            raise ValidationError("Comanda indisponível.")
    if modality == Order.Modality.TABLE and (tab is None or tab.table_id is None):
        raise ValidationError("Atendimento na mesa requer comanda vinculada à mesa.")
    lines = [price_item(branch, item) for item in items]
    order = Order.objects.create(branch=branch, tab=tab, channel=channel, modality=modality, created_by=user, idempotency_key=key, request_hash=digest)
    for line in lines:
        line.order = order
    OrderItem.objects.bulk_create(lines)
    return order, True

def order_total(order):
    return sum(((line.quantity * line.unit_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) for line in order.items.all()), Decimal("0.00"))

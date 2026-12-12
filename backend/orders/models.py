import uuid
from django.conf import settings
from django.db import models
from tenants.models import Branch

class ServiceTable(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name="service_tables")
    name = models.CharField(max_length=80)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["branch", "name"], name="orders_unique_table")]

class Tab(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Aberta"
        CLOSED = "closed", "Fechada"
        CANCELLED = "cancelled", "Cancelada"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name="tabs")
    table = models.ForeignKey(ServiceTable, on_delete=models.PROTECT, null=True, blank=True, related_name="tabs")
    label = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    opened_at = models.DateTimeField(auto_now_add=True)
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="opened_tabs")

    class Meta:
        indexes = [models.Index(fields=["branch", "status"], name="orders_tab_status")]

class Order(models.Model):
    class Channel(models.TextChoices):
        CASHIER = "cashier", "Caixa"
        ATTENDANT = "attendant", "Atendente"
        KIOSK = "kiosk", "Totem"
        TABLE = "table", "Autoatendimento na mesa"
        WEB = "web", "Web"
        WHATSAPP = "whatsapp", "WhatsApp"
        MARKETPLACE = "marketplace", "Marketplace"

    class Modality(models.TextChoices):
        TABLE = "table", "Mesa"
        PICKUP = "pickup", "Retirada"
        DELIVERY = "delivery", "Entrega"
        TAKEAWAY = "takeaway", "Para levar"

    class Production(models.TextChoices):
        PENDING = "pending", "Pendente"
        PREPARING = "preparing", "Em preparo"
        READY = "ready", "Pronto"
        COMPLETED = "completed", "Concluído"
        CANCELLED = "cancelled", "Cancelado"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name="orders")
    tab = models.ForeignKey(Tab, on_delete=models.PROTECT, null=True, blank=True, related_name="orders")
    channel = models.CharField(max_length=20, choices=Channel.choices)
    modality = models.CharField(max_length=20, choices=Modality.choices)
    production_status = models.CharField(max_length=20, choices=Production.choices, default=Production.PENDING)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_orders")
    created_at = models.DateTimeField(auto_now_add=True)
    idempotency_key = models.UUIDField()
    request_hash = models.CharField(max_length=64)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["branch", "idempotency_key"], name="orders_unique_request")]
        indexes = [models.Index(fields=["branch", "production_status", "created_at"], name="orders_production_queue")]

class OrderItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    product_name = models.CharField(max_length=180)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.TextField(blank=True)
    options_snapshot = models.JSONField(default=list)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="orders_item_positive_qty"),
            models.CheckConstraint(condition=models.Q(unit_price__gte=0), name="orders_item_positive_price"),
        ]

class Payment(models.Model):
    class Method(models.TextChoices):
        PIX = "pix", "Pix"
        CASH = "cash", "Dinheiro"
        CREDIT = "credit", "Crédito"
        DEBIT = "debit", "Débito"
        OTHER = "other", "Outro"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name="payments")
    tab = models.ForeignKey(Tab, on_delete=models.PROTECT, null=True, blank=True, related_name="payments")
    order = models.ForeignKey(Order, on_delete=models.PROTECT, null=True, blank=True, related_name="payments")
    method = models.CharField(max_length=12, choices=Method.choices)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    idempotency_key = models.UUIDField()
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="recorded_payments")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="orders_payment_positive"),
            models.CheckConstraint(condition=(models.Q(tab__isnull=False, order__isnull=True) | models.Q(tab__isnull=True, order__isnull=False)), name="orders_payment_one_target"),
            models.UniqueConstraint(fields=["branch", "idempotency_key"], name="orders_payment_unique_key"),
        ]

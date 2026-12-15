from django.conf import settings
from django.db import models
import uuid

class Company(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=180)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

class Branch(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="branches")
    name = models.CharField(max_length=180)
    city = models.CharField(max_length=120, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["company", "name"], name="unique_branch_name_per_company")]

class Membership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Proprietário"
        MANAGER = "manager", "Gerente"
        ATTENDANT = "attendant", "Atendente"
        KITCHEN = "kitchen", "Cozinha"
        CASHIER = "cashier", "Caixa"
        COURIER = "courier", "Entregador"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="tenant_memberships")
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name="memberships")
    role = models.CharField(max_length=20, choices=Role.choices)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "branch", "role"], name="unique_branch_member_role")]

import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="Company", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("name", models.CharField(max_length=180)),
            ("active", models.BooleanField(default=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
        ]),
        migrations.CreateModel(name="Branch", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("name", models.CharField(max_length=180)),
            ("active", models.BooleanField(default=True)),
            ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="branches", to="tenants.company")),
        ], options={"constraints": [models.UniqueConstraint(fields=("company", "name"), name="unique_branch_name_per_company")]}),
        migrations.CreateModel(name="Membership", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("role", models.CharField(choices=[("owner","Proprietário"),("manager","Gerente"),("attendant","Atendente"),("kitchen","Cozinha"),("cashier","Caixa"),("courier","Entregador")], max_length=20)),
            ("active", models.BooleanField(default=True)),
            ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="memberships", to="tenants.branch")),
            ("user", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="tenant_memberships", to=settings.AUTH_USER_MODEL)),
        ], options={"constraints": [models.UniqueConstraint(fields=("user","branch","role"), name="unique_branch_member_role")]}),
    ]

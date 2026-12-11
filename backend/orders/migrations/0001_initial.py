import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("tenants", "0001_initial"),
        ("catalog", "0002_product_options"),
    ]
    operations = [
        migrations.CreateModel(name="ServiceTable", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("name", models.CharField(max_length=80)),
            ("active", models.BooleanField(default=True)),
            ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="service_tables", to="tenants.branch")),
        ], options={"constraints": [models.UniqueConstraint(fields=("branch","name"), name="orders_unique_table")]}),
        migrations.CreateModel(name="Tab", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("label", models.CharField(blank=True, max_length=100)),
            ("status", models.CharField(choices=[("open","Aberta"),("closed","Fechada"),("cancelled","Cancelada")], default="open", max_length=12)),
            ("opened_at", models.DateTimeField(auto_now_add=True)),
            ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="tabs", to="tenants.branch")),
            ("table", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="tabs", to="orders.servicetable")),
            ("opened_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="opened_tabs", to=settings.AUTH_USER_MODEL)),
        ], options={"indexes": [models.Index(fields=["branch","status"], name="orders_tab_status")]}),
        migrations.CreateModel(name="Order", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("channel", models.CharField(choices=[("cashier","Caixa"),("attendant","Atendente"),("kiosk","Totem"),("table","Autoatendimento na mesa"),("web","Web"),("whatsapp","WhatsApp"),("marketplace","Marketplace")], max_length=20)),
            ("modality", models.CharField(choices=[("table","Mesa"),("pickup","Retirada"),("delivery","Entrega"),("takeaway","Para levar")], max_length=20)),
            ("production_status", models.CharField(choices=[("pending","Pendente"),("preparing","Em preparo"),("ready","Pronto"),("completed","Concluído"),("cancelled","Cancelado")], default="pending", max_length=20)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("idempotency_key", models.UUIDField()),
            ("request_hash", models.CharField(max_length=64)),
            ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="orders", to="tenants.branch")),
            ("tab", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="orders", to="orders.tab")),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_orders", to=settings.AUTH_USER_MODEL)),
        ], options={"constraints": [models.UniqueConstraint(fields=("branch","idempotency_key"), name="orders_unique_request")], "indexes": [models.Index(fields=["branch","production_status","created_at"], name="orders_production_queue")]}),
        migrations.CreateModel(name="OrderItem", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("product_name", models.CharField(max_length=180)),
            ("quantity", models.DecimalField(decimal_places=3, max_digits=12)),
            ("unit_price", models.DecimalField(decimal_places=2, max_digits=12)),
            ("note", models.TextField(blank=True)),
            ("options_snapshot", models.JSONField(default=list)),
            ("order", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="items", to="orders.order")),
            ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="catalog.product")),
        ], options={"constraints": [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="orders_item_positive_qty"),
            models.CheckConstraint(condition=models.Q(unit_price__gte=0), name="orders_item_positive_price"),
        ]}),
    ]

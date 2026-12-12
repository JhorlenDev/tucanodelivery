import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("orders", "0001_initial"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="Payment", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("method", models.CharField(max_length=12, choices=[("pix","Pix"),("cash","Dinheiro"),("credit","Crédito"),("debit","Débito"),("other","Outro")])),
            ("amount", models.DecimalField(max_digits=18, decimal_places=2)),
            ("idempotency_key", models.UUIDField()),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="payments", to="tenants.branch")),
            ("tab", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="payments", to="orders.tab")),
            ("order", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="payments", to="orders.order")),
            ("recorded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="recorded_payments", to=settings.AUTH_USER_MODEL)),
        ], options={"constraints": [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="orders_payment_positive"),
            models.CheckConstraint(condition=(models.Q(tab__isnull=False, order__isnull=True) | models.Q(tab__isnull=True, order__isnull=False)), name="orders_payment_one_target"),
            models.UniqueConstraint(fields=("branch","idempotency_key"), name="orders_payment_unique_key"),
        ]}),
    ]

import uuid
import django.db.models.deletion as deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("orders", "0002_payment"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="CashTerminal", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("name", models.CharField(max_length=80)),
            ("active", models.BooleanField(default=True)),
            ("branch", models.ForeignKey(on_delete=deletion.PROTECT, related_name="cash_terminals", to="tenants.branch")),
        ], options={"constraints": [models.UniqueConstraint(fields=("branch","name"), name="orders_unique_cash_terminal")]}),
        migrations.CreateModel(name="CashSession", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("opened_at", models.DateTimeField(auto_now_add=True)),
            ("opening_amount", models.DecimalField(max_digits=18, decimal_places=2)),
            ("closed_at", models.DateTimeField(null=True, blank=True)),
            ("counted_amount", models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)),
            ("expected_amount", models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)),
            ("terminal", models.ForeignKey(on_delete=deletion.PROTECT, related_name="sessions", to="orders.cashterminal")),
            ("opened_by", models.ForeignKey(on_delete=deletion.PROTECT, related_name="opened_cash_sessions", to=settings.AUTH_USER_MODEL)),
            ("closed_by", models.ForeignKey(on_delete=deletion.PROTECT, null=True, blank=True, related_name="closed_cash_sessions", to=settings.AUTH_USER_MODEL)),
        ], options={"constraints": [
            models.UniqueConstraint(fields=("terminal",), condition=models.Q(closed_at__isnull=True), name="orders_one_open_cash_session"),
            models.CheckConstraint(condition=models.Q(opening_amount__gte=0), name="orders_cash_opening_nonnegative"),
            models.CheckConstraint(condition=models.Q(counted_amount__isnull=True) | models.Q(counted_amount__gte=0), name="orders_cash_count_nonnegative"),
            models.CheckConstraint(condition=(models.Q(closed_at__isnull=True, closed_by__isnull=True, counted_amount__isnull=True, expected_amount__isnull=True) | models.Q(closed_at__isnull=False, closed_by__isnull=False, counted_amount__isnull=False, expected_amount__isnull=False)), name="orders_cash_close_complete"),
        ]}),
        migrations.CreateModel(name="CashMovement", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("kind", models.CharField(max_length=12, choices=[("supply","Suprimento"),("withdrawal","Sangria")])),
            ("amount", models.DecimalField(max_digits=18, decimal_places=2)),
            ("reason", models.CharField(max_length=250)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("idempotency_key", models.UUIDField()),
            ("session", models.ForeignKey(on_delete=deletion.PROTECT, related_name="movements", to="orders.cashsession")),
            ("recorded_by", models.ForeignKey(on_delete=deletion.PROTECT, related_name="cash_movements", to=settings.AUTH_USER_MODEL)),
        ], options={"constraints": [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="orders_cash_movement_positive"),
            models.UniqueConstraint(fields=("session","idempotency_key"), name="orders_cash_movement_key"),
        ]}),
    ]

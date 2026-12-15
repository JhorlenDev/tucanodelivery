from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("orders", "0006_order_dispatched_at"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.AddField(model_name="order", name="completed_at", field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name="order", name="completed_by", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="completed_orders", to=settings.AUTH_USER_MODEL)),
        migrations.AddField(model_name="order", name="completion_recipient", field=models.CharField(blank=True, max_length=120)),
    ]

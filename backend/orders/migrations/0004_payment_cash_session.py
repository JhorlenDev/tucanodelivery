import django.db.models.deletion
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("orders", "0003_cash_control")]
    operations = [
        migrations.AddField(model_name="payment", name="cash_session", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="payments", to="orders.cashsession")),
    ]

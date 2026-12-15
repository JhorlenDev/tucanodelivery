from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("orders", "0005_order_tracking")]
    operations = [migrations.AddField(model_name="order", name="dispatched_at", field=models.DateTimeField(blank=True, null=True))]

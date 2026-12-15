from django.db import migrations, models


def number_existing_orders(apps, schema_editor):
    Order = apps.get_model('orders', 'Order')
    branch_id = None
    number = 0
    for order in Order.objects.using(schema_editor.connection.alias).order_by('branch_id', 'created_at', 'id').iterator():
        if order.branch_id != branch_id:
            branch_id = order.branch_id
            number = 0
        number += 1
        Order.objects.using(schema_editor.connection.alias).filter(pk=order.pk).update(number=number)


class Migration(migrations.Migration):
    dependencies = [('orders', '0004_payment_cash_session')]
    operations = [
        migrations.AddField(model_name='order', name='number', field=models.PositiveBigIntegerField(blank=True, editable=False, null=True)),
        migrations.AddField(model_name='order', name='preparation_started_at', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='order', name='ready_at', field=models.DateTimeField(blank=True, null=True)),
        migrations.RunPython(number_existing_orders, migrations.RunPython.noop),
        migrations.AddConstraint(model_name='order', constraint=models.UniqueConstraint(fields=('branch', 'number'), name='orders_unique_branch_number')),
    ]

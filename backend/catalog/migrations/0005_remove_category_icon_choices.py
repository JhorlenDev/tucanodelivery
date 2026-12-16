from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("catalog", "0004_category_icon")]

    operations = [
        migrations.AlterField(
            model_name="category",
            name="icon",
            field=models.CharField(blank=True, default="", max_length=32),
        ),
    ]

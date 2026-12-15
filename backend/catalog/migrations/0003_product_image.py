from django.db import migrations, models
import catalog.models


class Migration(migrations.Migration):
    dependencies = [("catalog", "0002_product_options")]

    operations = [
        migrations.AddField(
            model_name="product",
            name="image",
            field=models.ImageField(blank=True, upload_to=catalog.models.product_image_path),
        ),
    ]

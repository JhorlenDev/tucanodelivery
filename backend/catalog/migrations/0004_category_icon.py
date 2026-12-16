from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("catalog", "0003_product_image")]

    operations = [
        migrations.AddField(
            model_name="category",
            name="icon",
            field=models.CharField(
                blank=True,
                choices=[
                    ("pizza", "pizza"), ("burger", "burger"), ("sandwich", "sandwich"),
                    ("pastel", "pastel"), ("drumstick", "drumstick"), ("egg", "egg"),
                    ("salad", "salad"), ("soup", "soup"), ("utensils", "utensils"),
                    ("chef-hat", "chef-hat"), ("beef", "beef"), ("fish", "fish"),
                    ("shrimp", "shrimp"), ("sausage", "sausage"), ("cookie", "cookie"),
                    ("cake", "cake"), ("ice-cream", "ice-cream"), ("candy", "candy"),
                    ("coffee", "coffee"), ("cup", "cup"), ("beer", "beer"),
                    ("wine", "wine"), ("bottle", "bottle"), ("soda", "soda"),
                    ("juice", "juice"), ("apple", "apple"), ("banana", "banana"),
                    ("cherry", "cherry"), ("carrot", "carrot"), ("wheat", "wheat"),
                    ("flame", "flame"), ("combo", "combo"),
                ],
                default="",
                max_length=32,
            ),
        ),
    ]

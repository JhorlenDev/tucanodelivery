from io import BytesIO
import tempfile
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.test import override_settings
from PIL import Image
from rest_framework.test import APIClient
from tenants.models import Company, Branch, Membership
from .models import Category, Product

class CatalogTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.settings_override = override_settings(MEDIA_ROOT=self.media.name)
        self.settings_override.enable()
        self.user = get_user_model().objects.create_user(username="manager")
        self.a = Company.objects.create(name="A")
        self.b = Company.objects.create(name="B")
        self.branch = Branch.objects.create(company=self.a, name="Main")
        self.other = Branch.objects.create(company=self.b, name="Main")
        self.member = Membership.objects.create(user=self.user, branch=self.branch, role=Membership.Role.MANAGER)
        self.category = Category.objects.create(company=self.a, name="Food")
        self.foreign = Category.objects.create(company=self.b, name="Food")
        self.product = Product.objects.create(category=self.foreign, name="Hidden", price="10")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.url = f"/api/v1/catalog/{self.branch.pk}/products/"

    def tearDown(self):
        self.settings_override.disable()
        self.media.cleanup()
        super().tearDown()

    def image_upload(self):
        content = BytesIO()
        Image.new("RGB", (32, 32), "#0b3d3b").save(content, format="PNG")
        return SimpleUploadedFile("produto.png", content.getvalue(), content_type="image/png")

    def test_create_and_list(self):
        result = self.client.post(self.url, {"category": str(self.category.pk), "name": "Pastel", "price": "12.50"})
        self.assertEqual(result.status_code, 201)
        self.assertEqual(self.client.get(self.url).data["count"], 1)

    def test_category_icon_can_be_created_updated_and_removed(self):
        url = f"/api/v1/catalog/{self.branch.pk}/categories/"
        created = self.client.post(url, {"name": "Pizzas", "icon": "pizza", "active": True})
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["icon"], "pizza")
        updated = self.client.patch(url + str(created.data["id"]) + "/", {"icon": ""})
        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertEqual(updated.data["icon"], "")

    def test_category_rejects_unknown_icon(self):
        url = f"/api/v1/catalog/{self.branch.pk}/categories/"
        result = self.client.post(url, {"name": "Inválida", "icon": "emoji-pizza", "active": True})
        self.assertEqual(result.status_code, 400)
        self.assertIn("icon", result.data)

    def test_category_accepts_additional_snack_icon(self):
        url = f"/api/v1/catalog/{self.branch.pk}/categories/"
        result = self.client.post(url, {"name": "Salgados", "icon": "pastel-halfmoon", "active": True})
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(result.data["icon"], "pastel-halfmoon")

    def test_existing_category_without_icon_is_preserved(self):
        url = f"/api/v1/catalog/{self.branch.pk}/categories/{self.category.pk}/"
        result = self.client.get(url)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["icon"], "")

    def test_create_with_device_image_returns_media_url(self):
        result = self.client.post(self.url, {"category": str(self.category.pk), "name": "Com foto", "price": "12.50", "image": self.image_upload()}, format="multipart")
        self.assertEqual(result.status_code, 201, result.data)
        self.assertIn("/media/products/", result.data["image_url"])
        product = Product.objects.get(pk=result.data["id"])
        self.assertTrue(product.image.storage.exists(product.image.name))

    def test_foreign_category_rejected(self):
        self.assertEqual(self.client.post(self.url, {"category": str(self.foreign.pk), "name": "Invalid", "price": "10"}).status_code, 400)

    def test_foreign_product_and_branch_hidden(self):
        self.assertEqual(self.client.get(self.url + str(self.product.pk) + "/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/v1/catalog/{self.other.pk}/products/").status_code, 404)

    def test_attendant_cannot_write(self):
        self.member.role = Membership.Role.ATTENDANT
        self.member.save()
        self.assertEqual(self.client.post(self.url, {"category": str(self.category.pk), "name": "Invalid", "price": "10"}).status_code, 403)

    def test_negative_price_rejected(self):
        self.assertEqual(self.client.post(self.url, {"category": str(self.category.pk), "name": "Invalid", "price": "-1"}).status_code, 400)

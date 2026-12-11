from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from tenants.models import Company, Branch, Membership
from .models import Category, Product

class CatalogTests(TestCase):
    def setUp(self):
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

    def test_create_and_list(self):
        result = self.client.post(self.url, {"category": str(self.category.pk), "name": "Pastel", "price": "12.50"})
        self.assertEqual(result.status_code, 201)
        self.assertEqual(self.client.get(self.url).data["count"], 1)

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

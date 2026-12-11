from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from tenants.models import Company, Branch, Membership
from .models import Category, Product, OptionGroup

class OptionsTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username="owner")
        company = Company.objects.create(name="A")
        other = Company.objects.create(name="B")
        branch = Branch.objects.create(company=company, name="Main")
        Membership.objects.create(user=user, branch=branch, role=Membership.Role.OWNER)
        self.product = Product.objects.create(category=Category.objects.create(company=company, name="C"), name="P", price=10)
        foreign = Product.objects.create(category=Category.objects.create(company=other, name="C"), name="P", price=10)
        self.foreign_group = OptionGroup.objects.create(product=foreign, name="Private")
        self.group = OptionGroup.objects.create(product=self.product, name="Generic")
        self.client = APIClient()
        self.client.force_authenticate(user)
        self.base = f"/api/v1/catalog/{branch.pk}/"

    def test_create_group_and_option(self):
        response = self.client.post(self.base+"option-groups/", {"product":str(self.product.pk),"name":"Attribute","min_choices":1,"max_choices":2})
        self.assertEqual(response.status_code,201, response.data)
        response = self.client.post(self.base+"options/", {"group":response.data["id"],"name":"Choice","price_delta":"2.50"})
        self.assertEqual(response.status_code,201, response.data)

    def test_invalid_limits(self):
        self.assertEqual(self.client.post(self.base+"option-groups/", {"product":str(self.product.pk),"name":"Invalid","min_choices":3,"max_choices":1}).status_code,400)

    def test_foreign_group(self):
        self.assertEqual(self.client.post(self.base+"options/", {"group":str(self.foreign_group.pk),"name":"Invalid","price_delta":"0"}).status_code,400)
        self.assertEqual(self.client.get(self.base+"option-groups/"+str(self.foreign_group.pk)+"/").status_code,404)

    def test_negative_price(self):
        self.assertEqual(self.client.post(self.base+"options/", {"group":str(self.group.pk),"name":"Invalid","price_delta":"-1"}).status_code,400)

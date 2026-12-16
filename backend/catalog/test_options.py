from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from tenants.models import Company, Branch, Membership
from .models import Category, Product, OptionGroup, ProductOption

class OptionsTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username="owner")
        company = Company.objects.create(name="A")
        other = Company.objects.create(name="B")
        branch = self.branch = Branch.objects.create(company=company, name="Main")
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

    def patch_group(self, group, data):
        return self.client.patch(f"{self.base}option-groups/{group.pk}/", data, format="json")

    def patch_option(self, option, data):
        return self.client.patch(f"{self.base}options/{option.pk}/", data, format="json")

    def test_edit_and_archive_group(self):
        response = self.patch_group(self.group, {"name":"Sauces","min_choices":1,"max_choices":3})
        self.assertEqual(response.status_code,200, response.data)
        for active in (False, True):
            response = self.patch_group(self.group, {"active":active})
            self.assertEqual(response.status_code,200, response.data)
            self.group.refresh_from_db()
            self.assertEqual((self.group.name,self.group.min_choices,self.group.max_choices,self.group.active), ("Sauces",1,3,active))

    def test_edit_keeps_limits_valid(self):
        for data in ({"min_choices":2}, {"max_choices":0}, {"min_choices":-1}):
            self.assertEqual(self.patch_group(self.group, data).status_code,400, data)

    def test_edit_rejects_duplicate_names(self):
        other = OptionGroup.objects.create(product=self.product, name="Other")
        ProductOption.objects.create(group=self.group, name="First")
        second = ProductOption.objects.create(group=self.group, name="Second")
        group_message = "Já existe um grupo com este nome neste produto."
        option_message = "Já existe uma opção com este nome neste grupo."
        for response, message in (
            (self.patch_group(other, {"name":"Generic"}), group_message),
            (self.client.post(self.base+"option-groups/", {"product":str(self.product.pk),"name":"Generic"}), group_message),
            (self.patch_option(second, {"name":"First"}), option_message),
            (self.client.post(self.base+"options/", {"group":str(self.group.pk),"name":"First"}), option_message),
        ):
            self.assertEqual(response.status_code,400)
            self.assertEqual(response.data["non_field_errors"], [message])

    def test_edit_and_archive_option(self):
        option = ProductOption.objects.create(group=self.group, name="Cheese", price_delta=Decimal("2.00"))
        response = self.patch_option(option, {"name":"Extra cheese","price_delta":"3.50"})
        self.assertEqual(response.status_code,200, response.data)
        for active in (False, True):
            response = self.patch_option(option, {"active":active})
            self.assertEqual(response.status_code,200, response.data)
            option.refresh_from_db()
            self.assertEqual((option.name,option.price_delta,option.active), ("Extra cheese",Decimal("3.50"),active))
        self.assertEqual(self.patch_option(option, {"price_delta":"-1"}).status_code,400)

    def test_foreign_group_cannot_be_edited(self):
        option = ProductOption.objects.create(group=self.foreign_group, name="Private")
        self.assertEqual(self.patch_group(self.foreign_group, {"active":False}).status_code,404)
        self.assertEqual(self.patch_option(option, {"active":False}).status_code,404)

    def test_attendant_can_read_but_not_edit(self):
        attendant = get_user_model().objects.create_user(username="attendant")
        Membership.objects.create(user=attendant, branch=self.branch, role=Membership.Role.ATTENDANT)
        self.client.force_authenticate(attendant)
        self.assertEqual(self.client.get(self.base+"option-groups/").status_code,200)
        self.assertEqual(self.patch_group(self.group, {"active":False}).status_code,403)

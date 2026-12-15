import uuid
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from tenants.models import Company, Branch, Membership
from catalog.models import Category, Product, OptionGroup, ProductOption
from .models import Order, ServiceTable, Tab

class OrderApiTests(TestCase):
    def setUp(self):
        company = Company.objects.create(name="A")
        other = Company.objects.create(name="B")
        self.branch = Branch.objects.create(company=company, name="Main")
        self.other = Branch.objects.create(company=other, name="Main")
        self.user = get_user_model().objects.create_user(username="seller")
        self.membership = Membership.objects.create(user=self.user, branch=self.branch, role=Membership.Role.OWNER)
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.base = f"/api/v1/service/{self.branch.pk}/"
        self.product = Product.objects.create(category=Category.objects.create(company=company, name="C"), name="P", price="10.00")
        self.foreign = Product.objects.create(category=Category.objects.create(company=other, name="C"), name="F", price="10.00")
        self.group = OptionGroup.objects.create(product=self.product, name="Required", min_choices=1)
        self.option = ProductOption.objects.create(group=self.group, name="Extra", price_delta="2.50")
        self.payload = {"key":str(uuid.uuid4()),"channel":"cashier","modality":"takeaway","items":[{"product":str(self.product.pk),"quantity":"2","options":[str(self.option.pk)]}]}

    def test_table_tab_and_order(self):
        table = self.client.post(self.base+"tables/", {"name":"1"})
        self.assertEqual(table.status_code,201,table.data)
        tab = self.client.post(self.base+"tabs/", {"table_id":table.data["id"]})
        self.assertEqual(tab.status_code,201,tab.data)
        self.payload.update(modality="table",tab_id=tab.data["id"])
        result = self.client.post(self.base+"orders/",self.payload,format="json")
        self.assertEqual(result.status_code,201,result.data)
        self.assertEqual(result.data["total"],"25.00")

    def test_idempotent_retry(self):
        first = self.client.post(self.base+"orders/",self.payload,format="json")
        second = self.client.post(self.base+"orders/",self.payload,format="json")
        self.assertEqual(first.status_code,201,first.data)
        self.assertEqual(second.status_code,200,second.data)
        self.assertEqual(first.data["id"],second.data["id"])
        self.assertEqual(Order.objects.count(),1)
        self.payload["items"][0]["quantity"]="3"
        self.assertEqual(self.client.post(self.base+"orders/",self.payload,format="json").status_code,400)

    def test_number_is_sequential_and_retry_reuses_it(self):
        first = self.client.post(self.base + "orders/", self.payload, format="json")
        retry = self.client.post(self.base + "orders/", self.payload, format="json")
        self.payload["key"] = str(uuid.uuid4())
        second = self.client.post(self.base + "orders/", self.payload, format="json")
        self.assertEqual(first.data["number"], 1)
        self.assertEqual(retry.data["number"], 1)
        self.assertEqual(second.data["number"], 2)

    def test_order_details_include_creator_time_and_items(self):
        self.user.first_name = "Ana"
        self.user.last_name = "Silva"
        self.user.save()
        self.payload["items"][0]["note"] = "Sem cebola"
        created = self.client.post(self.base+"orders/", self.payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        detail = self.client.get(self.base+"orders/"+created.data["id"]+"/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["created_by_name"], "Ana Silva")
        self.assertTrue(detail.data["created_at"])
        self.assertEqual(detail.data["items"][0]["note"], "Sem cebola")
        self.assertEqual(detail.data["items"][0]["options_snapshot"][0]["name"], "Extra")
        listing = self.client.get(self.base+"orders/")
        self.assertEqual(listing.data["results"][0]["created_by_name"], "Ana Silva")

    def test_order_details_do_not_expose_other_branch(self):
        foreign_user = get_user_model().objects.create_user(username="foreign_operator")
        foreign_order = Order.objects.create(branch=self.other, created_by=foreign_user,
            channel="cashier", modality="takeaway", idempotency_key=uuid.uuid4(), request_hash="0"*64)
        self.assertEqual(self.client.get(self.base+"orders/"+str(foreign_order.pk)+"/").status_code, 404)

    def test_required_option(self):
        self.payload["items"][0]["options"]=[]
        self.assertEqual(self.client.post(self.base+"orders/",self.payload,format="json").status_code,400)
        self.assertEqual(Order.objects.count(),0)

    def test_foreign_product_and_branch(self):
        self.payload["items"][0]["product"]=str(self.foreign.pk)
        self.assertEqual(self.client.post(self.base+"orders/",self.payload,format="json").status_code,400)
        self.assertEqual(self.client.get(f"/api/v1/service/{self.other.pk}/orders/").status_code,404)

    def test_foreign_table(self):
        table=ServiceTable.objects.create(branch=self.other,name="1")
        self.assertEqual(self.client.post(self.base+"tabs/",{"table_id":str(table.pk)}).status_code,400)

    def test_order_opens_and_reuses_table_account_idempotently(self):
        table = ServiceTable.objects.create(branch=self.branch, name="Mesa 1")
        self.payload.update(modality="table", table_id=str(table.pk))
        first = self.client.post(self.base+"orders/", self.payload, format="json")
        retry = self.client.post(self.base+"orders/", self.payload, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(retry.status_code, 200, retry.data)
        self.assertEqual(first.data["id"], retry.data["id"])
        self.payload["key"] = str(uuid.uuid4())
        second = self.client.post(self.base+"orders/", self.payload, format="json")
        self.assertEqual(second.status_code, 201, second.data)
        self.assertEqual(first.data["tab"], second.data["tab"])
        self.assertEqual(Tab.objects.filter(table=table).count(), 1)
        self.assertEqual(Order.objects.filter(tab_id=first.data["tab"]).count(), 2)

    def test_table_order_rolls_back_account_for_invalid_item(self):
        table = ServiceTable.objects.create(branch=self.branch, name="Mesa 1")
        self.payload.update(modality="table", table_id=str(table.pk))
        self.payload["items"][0]["product"] = str(self.foreign.pk)
        self.assertEqual(self.client.post(self.base+"orders/", self.payload, format="json").status_code, 400)
        self.assertFalse(Tab.objects.filter(table=table).exists())

    def test_table_order_rejects_foreign_table(self):
        table = ServiceTable.objects.create(branch=self.other, name="Mesa 1")
        self.payload.update(modality="table", table_id=str(table.pk))
        self.assertEqual(self.client.post(self.base+"orders/", self.payload, format="json").status_code, 400)
        self.assertFalse(Tab.objects.filter(table=table).exists())

    def test_multiple_open_accounts_require_explicit_choice(self):
        table = ServiceTable.objects.create(branch=self.branch, name="Mesa 1")
        first = Tab.objects.create(branch=self.branch, table=table, opened_by=self.user)
        Tab.objects.create(branch=self.branch, table=table, opened_by=self.user)
        self.payload.update(modality="table", table_id=str(table.pk))
        self.assertEqual(self.client.post(self.base+"orders/", self.payload, format="json").status_code, 400)
        self.assertEqual(Order.objects.count(), 0)
        self.payload.pop("table_id")
        self.payload["tab_id"] = str(first.pk)
        result = self.client.post(self.base+"orders/", self.payload, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(str(result.data["tab"]), str(first.pk))

    def test_kitchen_cannot_create(self):
        self.membership.role=Membership.Role.KITCHEN
        self.membership.save()
        self.assertEqual(self.client.post(self.base+"orders/",self.payload,format="json").status_code,403)

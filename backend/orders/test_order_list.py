import uuid
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient
from tenants.models import Company, Branch, Membership
from catalog.models import Category, Product
from .models import Order, OrderItem, ServiceTable, Tab


class OrderListTests(TestCase):
    def setUp(self):
        company = Company.objects.create(name="A")
        self.branch = Branch.objects.create(company=company, name="Main")
        self.other = Branch.objects.create(company=Company.objects.create(name="B"), name="Main")
        self.product = Product.objects.create(category=Category.objects.create(company=company, name="C"), name="P", price="10.00")
        self.user = get_user_model().objects.create_user(username="joao")
        self.ana = get_user_model().objects.create_user(username="caixa2", first_name="Ana Souza")
        self.membership = Membership.objects.create(user=self.user, branch=self.branch, role=Membership.Role.ATTENDANT)
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.base = f"/api/v1/service/{self.branch.pk}/"
        self.number = 0

    def order(self, state="pending", branch=None, user=None, modality="takeaway", tab=None, number=None):
        self.number += 1
        order = Order.objects.create(branch=branch or self.branch, tab=tab, created_by=user or self.user,
            number=self.number if number is None else number, channel="attendant", modality=modality,
            idempotency_key=uuid.uuid4(), request_hash="0"*64, production_status=state)
        OrderItem.objects.create(order=order, product=self.product, product_name="P", quantity=1, unit_price="10.00")
        return order

    def get(self, **params):
        result = self.client.get(self.base + "orders/", params)
        self.assertEqual(result.status_code, 200, result.data)
        return result.data

    def ids(self, **params):
        return [item["id"] for item in self.get(**params)["results"]]

    def test_status_filter(self):
        orders = {state: str(self.order(state).pk) for state in Order.Production.values}
        for state, pk in orders.items():
            self.assertEqual(self.ids(status=state), [pk])
        self.assertEqual(set(self.ids(status="open")), {orders[s] for s in ("pending", "preparing", "ready")})
        self.assertEqual(self.client.get(self.base + "orders/", {"status": "xyz"}).status_code, 400)

    def test_open_first_ordering_is_opt_in(self):
        old_open, done, new_open = self.order("ready"), self.order("completed"), self.order("pending")
        expected = [str(o.pk) for o in (new_open, old_open, done)]
        self.assertEqual(self.ids(ordering="open_first"), expected)
        self.assertEqual(self.ids(), [str(o.pk) for o in (new_open, done, old_open)])

    def test_pages_keep_the_download_small(self):
        for _ in range(7):
            self.order("completed")
        first = self.get(page_size=3)
        self.assertEqual((first["count"], len(first["results"])), (7, 3))
        self.assertEqual(len(self.get(page_size=3, page=3)["results"]), 1)

    def test_search_by_what_the_screen_shows(self):
        table = ServiceTable.objects.create(branch=self.branch, name="Varanda 4")
        tab = Tab.objects.create(branch=self.branch, table=table, label="Aniversário", opened_by=self.user)
        seated = str(self.order(tab=tab, modality="table", number=7).pk)
        delivery = str(self.order(user=self.ana, modality="delivery", number=42).pk)
        big = str(self.order(modality="pickup", number=1234).pk)
        cases = {"P007": [seated], "#P007": [seated], "p042": [delivery], "1234": [big], "P1234": [big],
                 "varanda": [seated], "aniver": [seated], "ana souza": [delivery], "entrega": [delivery],
                 "retirada": [big], "nada disso": []}
        for term, expected in cases.items():
            self.assertEqual(self.ids(search=term), expected, term)
        self.assertEqual(set(self.ids(search="joao")), {seated, big})
        self.assertEqual(self.ids(search="joao", status="ready"), [])
        self.assertEqual(len(self.ids(search="   ")), 3)
        self.assertEqual(self.client.get(self.base + "orders/", {"search": "a\x00b"}).status_code, 200)

    def test_old_order_without_number_is_found_by_its_code(self):
        order = self.order()
        Order.objects.filter(pk=order.pk).update(number=None)
        self.assertEqual(self.ids(search=str(order.pk)[:8]), [str(order.pk)])

    def test_summary_counts_only_this_branch(self):
        for state in ("pending", "pending", "ready", "completed", "cancelled"):
            self.order(state)
        self.order(branch=self.other)
        summary = self.client.get(self.base + "orders/summary/").data
        self.assertEqual(summary, {"pending": 2, "preparing": 0, "ready": 1, "completed": 1, "cancelled": 1, "open": 3, "all": 5})
        self.assertEqual(len(self.ids(search="joao")), 5)

    def test_summary_needs_sales_permission(self):
        self.membership.role = Membership.Role.KITCHEN
        self.membership.save()
        self.assertEqual(self.client.get(self.base + "orders/summary/").status_code, 403)
        self.assertEqual(self.client.get(f"/api/v1/service/{self.other.pk}/orders/summary/").status_code, 404)

    def test_queries_do_not_grow_with_the_number_of_orders(self):
        def queries():
            with CaptureQueriesContext(connection) as captured:
                self.get(ordering="open_first", search="joao")
            return len(captured)
        self.order("completed")
        few = queries()
        for _ in range(10):
            self.order("completed")
        self.assertEqual(queries(), few)

    def test_open_accounts_can_be_requested_alone(self):
        opened = Tab.objects.create(branch=self.branch, opened_by=self.user)
        Tab.objects.create(branch=self.branch, opened_by=self.user, status="closed")
        result = self.client.get(self.base + "tabs/", {"status": "open"}).data
        self.assertEqual([item["id"] for item in result["results"]], [str(opened.pk)])
        self.assertEqual(self.client.get(self.base + "tabs/").data["count"], 2)
        self.assertEqual(self.client.get(self.base + "tabs/", {"status": "xyz"}).status_code, 400)

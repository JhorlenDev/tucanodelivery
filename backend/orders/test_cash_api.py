import uuid
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from tenants.models import Company, Branch, Membership
from catalog.models import Category, Product
from .models import CashTerminal, CashSession, Order, OrderItem


class CashApiTests(TestCase):
    def setUp(self):
        company = Company.objects.create(name="A")
        self.branch = Branch.objects.create(company=company, name="Main")
        self.other = Branch.objects.create(company=Company.objects.create(name="B"), name="Main")
        self.user = get_user_model().objects.create_user(username="cashier")
        self.membership = Membership.objects.create(user=self.user, branch=self.branch, role=Membership.Role.CASHIER)
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.base = f"/api/v1/service/{self.branch.pk}/"
        self.terminal = CashTerminal.objects.create(branch=self.branch, name="1")
        self.sessions = self.base + "cash/sessions/"

    def open_session(self):
        response = self.client.post(self.sessions, {"terminal_id": str(self.terminal.pk), "opening_amount": "50.00"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return self.sessions + response.data["id"] + "/"

    def movement(self, url, kind="supply", amount="10.00", key=None):
        return self.client.post(url + "movements/", {"key": str(key or uuid.uuid4()), "kind": kind, "amount": amount, "reason": "Teste"}, format="json")

    def test_terminal_creation_permissions(self):
        url = self.base + "cash/terminals/"
        self.assertEqual(self.client.post(url, {"name": "2"}).status_code, 403)
        self.membership.role = Membership.Role.MANAGER
        self.membership.save()
        self.assertEqual(self.client.post(url, {"name": "2"}).status_code, 201)
        self.assertEqual(self.client.post(url, {"name": "2"}).status_code, 400)

    def test_open_and_duplicate_session(self):
        self.open_session()
        response = self.client.post(self.sessions, {"terminal_id": str(self.terminal.pk), "opening_amount": "10.00"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get(self.sessions, {"state": "open"}).data["count"], 1)
        self.assertEqual(self.client.get(self.sessions, {"state": "closed"}).data["count"], 0)
        self.assertEqual(self.client.get(self.sessions, {"state": "invalid"}).status_code, 400)

    def test_movement_summary_and_close(self):
        url = self.open_session()
        self.assertEqual(self.movement(url).status_code, 201)
        self.assertEqual(self.movement(url, "withdrawal", "5.00").status_code, 201)
        self.assertEqual(self.movement(url, "withdrawal", "56.00").status_code, 400)
        self.assertEqual(self.client.get(url + "movements/").data["count"], 2)
        summary = self.client.get(url + "summary/")
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.data["expected_cash"], "55.00")
        self.assertEqual(summary.data["movements_by_kind"]["supply"], "10.00")
        self.assertEqual(summary.data["movements_by_kind"]["withdrawal"], "5.00")
        result = self.client.post(url + "close/", {"counted_amount": "53.00"}, format="json")
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(self.client.get(url + "summary/").data["difference"], "-2.00")
        self.assertEqual(self.movement(url).status_code, 400)

    def test_movement_idempotency(self):
        url = self.open_session()
        key = uuid.uuid4()
        first = self.movement(url, key=key)
        second = self.movement(url, key=key)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.data["id"], second.data["id"])
        self.assertEqual(self.movement(url, amount="11.00", key=key).status_code, 400)

    def test_operator_and_branch_isolation(self):
        url = self.open_session()
        other = get_user_model().objects.create_user(username="other")
        Membership.objects.create(user=other, branch=self.branch, role=Membership.Role.CASHIER)
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(self.sessions).data["count"], 0)
        self.assertEqual(self.client.get(url + "summary/").status_code, 404)
        self.assertEqual(self.movement(url).status_code, 404)
        self.assertEqual(self.client.post(url + "close/", {"counted_amount": "50.00"}).status_code, 404)
        self.client.force_authenticate(self.user)
        foreign = CashTerminal.objects.create(branch=self.other, name="1")
        self.assertEqual(self.client.post(self.sessions, {"terminal_id": str(foreign.pk), "opening_amount": "0.00"}, format="json").status_code, 400)
        self.assertEqual(self.client.get(f"/api/v1/service/{self.other.pk}/cash/sessions/").status_code, 404)

    def test_cash_and_pix_summary(self):
        url = self.open_session()
        session = CashSession.objects.get(terminal=self.terminal)
        order = Order.objects.create(branch=self.branch, created_by=self.user,
            channel=Order.Channel.CASHIER, modality=Order.Modality.PICKUP,
            idempotency_key=uuid.uuid4(), request_hash="0"*64)
        product = Product.objects.create(category=Category.objects.create(company=self.branch.company, name="C"), name="P", price="40.00")
        OrderItem.objects.create(order=order, product=product, product_name="P", quantity=1, unit_price="40.00")
        for method in ("cash", "pix"):
            result = self.client.post(self.base + "payments/", {"key": str(uuid.uuid4()), "method": method, "amount": "20.00", "order_id": str(order.pk), "cash_session_id": str(session.pk)}, format="json")
            self.assertEqual(result.status_code, 201, result.data)
        summary = self.client.get(url + "summary/")
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.data["expected_cash"], "70.00")
        self.assertEqual(summary.data["received_by_method"], {"cash": "20.00", "pix": "20.00"})

    def test_attendant_denied(self):
        self.membership.role = Membership.Role.ATTENDANT
        self.membership.save()
        self.assertEqual(self.client.get(self.sessions).status_code, 403)
        self.assertEqual(self.client.get(self.base + "cash/terminals/").status_code, 403)

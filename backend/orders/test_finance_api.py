import uuid
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from tenants.models import Company, Branch, Membership
from catalog.models import Category, Product
from .models import CashSession, CashTerminal, Tab, Order, OrderItem, Payment


class FinanceApiTests(TestCase):
    def setUp(self):
        company = Company.objects.create(name="A")
        self.branch = Branch.objects.create(company=company, name="Main")
        self.other = Branch.objects.create(company=Company.objects.create(name="B"), name="Main")
        self.user = get_user_model().objects.create_user(username="cashier")
        self.membership = Membership.objects.create(user=self.user, branch=self.branch, role=Membership.Role.CASHIER)
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.base = f"/api/v1/service/{self.branch.pk}/"
        self.tab = Tab.objects.create(branch=self.branch, opened_by=self.user)
        order = Order.objects.create(branch=self.branch, tab=self.tab, created_by=self.user,
            channel=Order.Channel.CASHIER, modality=Order.Modality.PICKUP,
            idempotency_key=uuid.uuid4(), request_hash="0"*64,
            production_status=Order.Production.COMPLETED)
        product = Product.objects.create(category=Category.objects.create(company=company, name="C"), name="P", price="20.00")
        OrderItem.objects.create(order=order, product=product, product_name="P", quantity=1, unit_price="20.00")
        self.payload = {"key": str(uuid.uuid4()), "method": "pix", "amount": "10.00", "tab_id": str(self.tab.pk)}
        self.balance = self.base + f"finance/tab/{self.tab.pk}/balance/"
        self.close = self.base + f"tabs/{self.tab.pk}/close/"

    def pay(self):
        return self.client.post(self.base + "payments/", self.payload, format="json")

    def test_split_payment_balance_and_close(self):
        self.assertEqual(self.pay().status_code, 201)
        self.assertEqual(self.client.get(self.balance).data["balance"], "10.00")
        self.assertEqual(self.client.post(self.close).status_code, 400)
        self.payload.update(key=str(uuid.uuid4()), method="cash")
        self.assertEqual(self.pay().status_code, 400)
        session = CashSession.objects.create(terminal=CashTerminal.objects.create(branch=self.branch, name="1"),
            opened_by=self.user, opening_amount="0.00")
        self.payload["cash_session_id"] = str(session.pk)
        self.assertEqual(self.pay().status_code, 201)
        result = self.client.post(self.close)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["status"], "closed")
        self.assertEqual(result.data["balance"], "0.00")

    def test_retry_does_not_duplicate(self):
        first = self.pay()
        second = self.pay()
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.data["id"], second.data["id"])
        self.assertEqual(Payment.objects.count(), 1)

    def test_invalid_amount_and_targets(self):
        self.payload["amount"] = "21.00"
        self.assertEqual(self.pay().status_code, 400)
        self.payload["amount"] = "0.00"
        self.assertEqual(self.pay().status_code, 400)
        self.payload.update(amount="1.00", order_id=str(uuid.uuid4()))
        self.assertEqual(self.pay().status_code, 400)
        self.assertEqual(Payment.objects.count(), 0)

    def test_branch_isolation(self):
        foreign = Tab.objects.create(branch=self.other, opened_by=self.user)
        self.payload["tab_id"] = str(foreign.pk)
        self.assertEqual(self.pay().status_code, 400)
        self.assertEqual(self.client.get(self.base + f"finance/tab/{foreign.pk}/balance/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/v1/service/{self.other.pk}/payments/").status_code, 404)

    def test_attendant_denied(self):
        self.membership.role = Membership.Role.ATTENDANT
        self.membership.save()
        self.assertEqual(self.pay().status_code, 403)
        self.assertEqual(self.client.get(self.balance).status_code, 403)
        self.assertEqual(self.client.post(self.close).status_code, 403)
        self.assertEqual(self.client.get(self.base + "payments/").status_code, 403)

    def test_list_filtered_and_paginated(self):
        self.assertEqual(self.pay().status_code, 201)
        result = self.client.get(self.base + "payments/", {"tab": str(self.tab.pk)})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["count"], 1)
        self.assertEqual(self.client.get(self.base + "payments/", {"tab": "invalid"}).status_code, 400)

import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from catalog.models import Category, Product
from tenants.models import Branch, Company, Membership

from .models import CashTerminal, Order, Payment


class SalesReportTests(TestCase):
    def setUp(self):
        self.branch = Branch.objects.create(company=Company.objects.create(name="A"), name="Centro")
        self.other = Branch.objects.create(company=Company.objects.create(name="B"), name="Centro")
        self.owner = self.person("dono", Membership.Role.OWNER, first_name="Dona Ana")
        self.client = APIClient()
        self.client.force_authenticate(self.owner)
        self.cheese = self.product(self.branch, "Pastel", "10.00")
        self.juice = self.product(self.branch, "Suco", "7.00")
        self.base = f"/api/v1/service/{self.branch.pk}/"
        self.terminal = CashTerminal.objects.create(branch=self.branch, name="Caixa 1")
        response = self.client.post(self.base + "cash/sessions/", {"terminal_id": str(self.terminal.pk), "opening_amount": "0"}, format="json")
        self.session = response.data["id"]
        self.start = timezone.now() - timedelta(hours=1)
        self.end = timezone.now() + timedelta(hours=1)

    def person(self, username, role, branch=None, **extra):
        user = get_user_model().objects.create_user(username=username, **extra)
        Membership.objects.create(user=user, branch=branch or self.branch, role=role)
        return user

    def product(self, branch, name, price):
        category, _ = Category.objects.get_or_create(company=branch.company, name="Cardápio")
        return Product.objects.create(category=category, name=name, price=price)

    def order(self, *items, client=None, base=None):
        response = (client or self.client).post((base or self.base) + "orders/", {
            "key": str(uuid.uuid4()), "channel": "cashier", "modality": "takeaway",
            "items": [{"product": str(product.pk), "quantity": quantity} for product, quantity in items],
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data

    def pay(self, order, method, amount):
        data = {"key": str(uuid.uuid4()), "order_id": order["id"], "method": method, "amount": amount,
                "cash_session_id": self.session if method == "cash" else None}
        response = self.client.post(self.base + "payments/", data, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data

    def report(self, start=None, end=None, base=None):
        return self.client.get((base or self.base) + "reports/sales/", {
            "start": (start or self.start).isoformat(), "end": (end or self.end).isoformat(),
        })

    def test_empty_period(self):
        data = self.report().data
        self.assertEqual(data["sales"], {"orders": 0, "total": "0.00", "average": "0.00"})
        self.assertEqual(data["payments"], {"methods": [], "received": "0.00", "reversed": "0.00", "net": "0.00"})
        self.assertEqual((data["products"], data["reversals"], data["cancellations"]["count"]), ([], [], 0))

    def test_sales_payments_reversals_and_cancellations(self):
        first = self.order((self.cheese, "2"), (self.juice, "1"))  # 27,00
        second = self.order((self.cheese, "1"))                     # 10,00
        cancelled = self.order((self.juice, "3"))                   # 21,00
        cash = self.pay(first, "cash", "20.00")
        self.pay(first, "pix", "7.00")
        self.pay(second, "cash", "10.00")
        response = self.client.post(self.base + f"payments/{cash['id']}/reversals/", {
            "key": str(uuid.uuid4()), "amount": "5.00", "reason": "Cobrado a mais", "cash_session_id": self.session,
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        response = self.client.post(self.base + f"orders/{cancelled['id']}/cancel/", {"reason": "Cliente desistiu"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)

        response = self.report()
        self.assertEqual(response.status_code, 200, response.data)
        data = response.data
        self.assertEqual(data["sales"], {"orders": 2, "total": "37.00", "average": "18.50"})
        self.assertEqual(data["products"], [
            {"name": "Pastel", "quantity": "3.000", "total": "30.00"},
            {"name": "Suco", "quantity": "1.000", "total": "7.00"},
        ])
        self.assertEqual(data["payments"]["methods"], [
            {"method": "pix", "received": "7.00", "reversed": "0.00", "net": "7.00"},
            {"method": "cash", "received": "30.00", "reversed": "5.00", "net": "25.00"},
        ])
        self.assertEqual((data["payments"]["received"], data["payments"]["reversed"], data["payments"]["net"]), ("37.00", "5.00", "32.00"))
        self.assertEqual((data["cancellations"]["count"], data["cancellations"]["total"]), (1, "21.00"))
        entry = data["cancellations"]["items"][0]
        self.assertEqual((entry["reason"], entry["cancelled_by_name"]), ("Cliente desistiu", "Dona Ana"))
        self.assertEqual([(item["amount"], item["method"], item["reason"]) for item in data["reversals"]], [("5.00", "cash", "Cobrado a mais")])

    def test_sale_and_money_follow_their_own_dates(self):
        order = self.order((self.cheese, "1"))
        payment = self.pay(order, "pix", "10.00")
        yesterday = timezone.now() - timedelta(days=1)
        Order.objects.filter(pk=order["id"]).update(created_at=yesterday)
        today = self.report().data
        self.assertEqual((today["sales"]["orders"], today["payments"]["net"]), (0, "10.00"))
        Payment.objects.filter(pk=payment["id"]).update(created_at=yesterday)
        Order.objects.filter(pk=order["id"]).update(created_at=timezone.now())
        today = self.report().data
        self.assertEqual((today["sales"]["total"], today["payments"]["net"]), ("10.00", "0.00"))

    def test_period_includes_the_start_and_excludes_the_end(self):
        order = self.order((self.cheese, "1"))
        moment = Order.objects.get(pk=order["id"]).created_at
        self.assertEqual(self.report(start=moment, end=moment + timedelta(hours=1)).data["sales"]["orders"], 1)
        self.assertEqual(self.report(start=moment - timedelta(hours=1), end=moment).data["sales"]["orders"], 0)

    def test_fractional_quantities_round_like_the_order(self):
        cheap = self.product(self.branch, "Granel", "0.33")
        first = self.order((cheap, "1.5"))
        self.order((cheap, "1.5"))
        data = self.report().data
        self.assertEqual(Decimal(data["sales"]["total"]), Decimal(first["total"]) * 2)

    def test_other_branch_stays_out(self):
        outsider = self.person("outro", Membership.Role.OWNER, self.other)
        client = APIClient()
        client.force_authenticate(outsider)
        self.order((self.product(self.other, "Alheio", "99.00"), "1"), client=client, base=f"/api/v1/service/{self.other.pk}/")
        self.assertEqual(self.report().data["sales"]["orders"], 0)
        self.assertEqual(self.report(base=f"/api/v1/service/{self.other.pk}/").status_code, 404)

    def test_only_management_sees_the_report(self):
        for username, role, expected in (("gerente", Membership.Role.MANAGER, 200), ("caixa", Membership.Role.CASHIER, 403),
                                         ("atendente", Membership.Role.ATTENDANT, 403), ("cozinha", Membership.Role.KITCHEN, 403)):
            self.client.force_authenticate(self.person(username, role))
            self.assertEqual(self.report().status_code, expected, username)

    def test_invalid_periods(self):
        url = self.base + "reports/sales/"
        for params in ({}, {"start": "ontem", "end": "hoje"}, {"start": "2026-13-01T00:00:00Z", "end": "2026-13-02T00:00:00Z"}):
            self.assertEqual(self.client.get(url, params).status_code, 400, params)
        self.assertEqual(self.report(start=self.end, end=self.start).status_code, 400)
        self.assertEqual(self.report(start=self.start, end=self.start + timedelta(days=32)).status_code, 400)

    def test_query_count_does_not_grow_with_sales(self):
        def activity():
            paid = self.order((self.cheese, "1"), (self.juice, "2"))
            payment = self.pay(paid, "pix", "24.00")
            response = self.client.post(self.base + f"payments/{payment['id']}/reversals/", {
                "key": str(uuid.uuid4()), "amount": "1.00", "reason": "Ajuste",
            }, format="json")
            self.assertEqual(response.status_code, 201, response.data)
            cancelled = self.order((self.cheese, "1"))
            self.client.post(self.base + f"orders/{cancelled['id']}/cancel/", {"reason": "Teste"}, format="json")

        activity()
        with CaptureQueriesContext(connection) as before:
            self.report()
        expected = len(before)
        for _ in range(4):
            activity()
        with self.assertNumQueries(expected):
            data = self.report().data
        self.assertEqual((data["sales"]["orders"], data["cancellations"]["count"], len(data["reversals"])), (5, 5, 5))

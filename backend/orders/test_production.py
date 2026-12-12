import uuid
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from tenants.models import Company, Branch, Membership
from .models import Order


class ProductionApiTests(TestCase):
    def setUp(self):
        self.branch = Branch.objects.create(company=Company.objects.create(name="A"), name="Main")
        self.other = Branch.objects.create(company=Company.objects.create(name="B"), name="Main")
        self.user = get_user_model().objects.create_user(username="cook")
        self.membership = Membership.objects.create(user=self.user, branch=self.branch, role=Membership.Role.KITCHEN)
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.base = f"/api/v1/service/{self.branch.pk}/production/"
        self.order = self.make_order(self.branch)

    def make_order(self, branch, state=Order.Production.PENDING):
        return Order.objects.create(branch=branch, created_by=self.user,
            channel=Order.Channel.CASHIER, modality=Order.Modality.PICKUP,
            idempotency_key=uuid.uuid4(), request_hash="0"*64, production_status=state)

    def change(self, state, order=None):
        return self.client.patch(self.base + f"{(order or self.order).pk}/",
                                 {"production_status": state}, format="json")

    def test_queue_isolated_and_excludes_terminal_orders(self):
        self.make_order(self.other)
        self.make_order(self.branch, Order.Production.COMPLETED)
        self.make_order(self.branch, Order.Production.CANCELLED)
        response = self.client.get(self.base)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([x["id"] for x in response.data["results"]], [str(self.order.pk)])

    def test_valid_transitions_and_retry(self):
        self.assertEqual(self.change("preparing").status_code, 200)
        self.assertEqual(self.change("preparing").status_code, 200)
        self.assertEqual(self.change("ready").status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.production_status, Order.Production.READY)

    def test_invalid_transitions(self):
        self.assertEqual(self.change("ready").status_code, 400)
        self.assertEqual(self.change("cancelled").status_code, 400)
        self.order.refresh_from_db()
        self.assertEqual(self.order.production_status, Order.Production.PENDING)

    def test_foreign_order_and_branch(self):
        foreign = self.make_order(self.other)
        self.assertEqual(self.change("preparing", foreign).status_code, 404)
        self.assertEqual(self.client.get(f"/api/v1/service/{self.other.pk}/production/").status_code, 404)

    def test_cashier_cannot_modify_production(self):
        self.membership.role = Membership.Role.CASHIER
        self.membership.save()
        self.assertEqual(self.change("preparing").status_code, 403)
        self.assertEqual(self.client.get(self.base).status_code, 403)

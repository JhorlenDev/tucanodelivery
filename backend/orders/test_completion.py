import uuid
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from tenants.models import Company, Branch, Membership
from .models import Order


class OrderCompletionTests(TestCase):
    def setUp(self):
        self.branch = Branch.objects.create(company=Company.objects.create(name="A"), name="Main")
        self.other = Branch.objects.create(company=Company.objects.create(name="B"), name="Main")
        self.user = get_user_model().objects.create_user(username="seller")
        self.membership = Membership.objects.create(user=self.user, branch=self.branch, role=Membership.Role.ATTENDANT)
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.order = self.make_order(self.branch)
        self.base = f"/api/v1/service/{self.branch.pk}/orders/"

    def make_order(self, branch):
        return Order.objects.create(branch=branch, created_by=self.user,
            channel=Order.Channel.ATTENDANT, modality=Order.Modality.PICKUP,
            idempotency_key=uuid.uuid4(), request_hash="0"*64,
            production_status=Order.Production.READY)

    def complete(self, order=None):
        return self.client.post(self.base + f"{(order or self.order).pk}/complete/")

    def test_complete_ready_order_and_retry(self):
        self.assertEqual(self.complete().status_code, 200)
        self.assertEqual(self.complete().status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.production_status, Order.Production.COMPLETED)

    def test_reject_unready_order(self):
        for state in (Order.Production.PENDING, Order.Production.PREPARING, Order.Production.CANCELLED):
            self.order.production_status = state
            self.order.save(update_fields=["production_status"])
            self.assertEqual(self.complete().status_code, 400)
            self.order.refresh_from_db()
            self.assertEqual(self.order.production_status, state)

    def test_reject_foreign_order(self):
        self.assertEqual(self.complete(self.make_order(self.other)).status_code, 404)

    def test_kitchen_cannot_complete_order(self):
        self.membership.role = Membership.Role.KITCHEN
        self.membership.save()
        self.assertEqual(self.complete().status_code, 403)

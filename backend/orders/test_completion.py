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

    def test_completion_records_actor_time_and_recipient_once(self):
        url = self.base + f"{self.order.pk}/complete/"
        first = self.client.post(url, {"recipient": "Maria"}, format="json")
        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.data["completed_at"])
        self.assertEqual(first.data["completed_by_name"], "seller")
        self.assertEqual(first.data["completion_recipient"], "Maria")
        retry = self.client.post(url, {"recipient": "Outra"}, format="json")
        self.assertEqual(retry.data["completed_at"], first.data["completed_at"])
        self.assertEqual(retry.data["completion_recipient"], "Maria")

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

    def test_delivery_dispatch_is_idempotent_and_requires_ready_delivery(self):
        self.order.modality = Order.Modality.DELIVERY
        self.order.save(update_fields=["modality"])
        url = self.base + f"{self.order.pk}/dispatch/"
        first = self.client.post(url)
        self.assertEqual(first.status_code, 200)
        self.assertIsNotNone(first.data["dispatched_at"])
        self.assertEqual(self.client.post(url).data["dispatched_at"], first.data["dispatched_at"])
        self.assertEqual(self.complete().status_code, 200)

    def test_dispatch_rejects_wrong_modality_and_unready(self):
        url = self.base + f"{self.order.pk}/dispatch/"
        self.assertEqual(self.client.post(url).status_code, 400)
        self.order.modality = Order.Modality.DELIVERY
        self.order.production_status = Order.Production.PREPARING
        self.order.save(update_fields=["modality", "production_status"])
        self.assertEqual(self.client.post(url).status_code, 400)

    def test_kitchen_cannot_dispatch(self):
        self.membership.role = Membership.Role.KITCHEN
        self.membership.save()
        self.assertEqual(self.client.post(self.base + f"{self.order.pk}/dispatch/").status_code, 403)

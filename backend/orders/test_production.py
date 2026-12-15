import uuid
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from django.utils import timezone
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

    def test_history_contains_only_finalized_orders_from_branch(self):
        completed = self.make_order(self.branch, Order.Production.COMPLETED)
        self.make_order(self.other, Order.Production.COMPLETED)
        response = self.client.get(self.base + "?history=1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([x["id"] for x in response.data["results"]], [str(completed.pk)])

    def test_history_filters_completion_by_explicit_day_boundaries(self):
        inside = self.make_order(self.branch, Order.Production.COMPLETED)
        outside = self.make_order(self.branch, Order.Production.COMPLETED)
        start = timezone.now().replace(hour=4, minute=0, second=0, microsecond=0)
        Order.objects.filter(pk=inside.pk).update(completed_at=start + timedelta(hours=2))
        Order.objects.filter(pk=outside.pk).update(completed_at=start - timedelta(minutes=1))

        response = self.client.get(self.base, {
            "history": "1",
            "completed_from": start.isoformat(),
            "completed_to": (start + timedelta(days=1)).isoformat(),
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["results"]], [str(inside.pk)])

    def test_history_rejects_incomplete_date_range(self):
        response = self.client.get(self.base, {"history": "1", "completed_from": timezone.now().isoformat()})
        self.assertEqual(response.status_code, 400)

    def test_valid_transitions_and_retry(self):
        first = self.change("preparing")
        self.assertEqual(first.status_code, 200)
        self.assertIsNotNone(first.data["preparation_started_at"])
        retry = self.change("preparing")
        self.assertEqual(retry.data["preparation_started_at"], first.data["preparation_started_at"])
        ready = self.change("ready")
        self.assertEqual(ready.status_code, 200)
        self.assertIsNotNone(ready.data["ready_at"])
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

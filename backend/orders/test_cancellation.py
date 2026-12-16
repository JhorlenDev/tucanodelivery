import uuid
from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from tenants.models import Company, Branch, Membership
from catalog.models import Category, Product
from .models import CashTerminal, Order, OrderItem, Payment, PaymentReversal, Tab
from .cash_services import open_cash, close_cash, cash_expected


class Scenario(TestCase):
    def setUp(self):
        company = Company.objects.create(name="A")
        self.branch = Branch.objects.create(company=company, name="Main")
        self.other = Branch.objects.create(company=Company.objects.create(name="B"), name="Main")
        self.product = Product.objects.create(category=Category.objects.create(company=company, name="C"), name="P", price="10.00")
        self.clients = {}
        self.users = {}
        for role in Membership.Role.values:
            user = get_user_model().objects.create_user(username=role)
            Membership.objects.create(user=user, branch=self.branch, role=role)
            client = APIClient()
            client.force_authenticate(user)
            self.users[role], self.clients[role] = user, client
        self.base = f"/api/v1/service/{self.branch.pk}/"

    def order(self, state=Order.Production.PENDING, tab=None, quantity=1, branch=None):
        order = Order.objects.create(branch=branch or self.branch, tab=tab, created_by=self.users["attendant"],
            channel=Order.Channel.ATTENDANT, modality=Order.Modality.PICKUP,
            idempotency_key=uuid.uuid4(), request_hash="0"*64, production_status=state)
        OrderItem.objects.create(order=order, product=self.product, product_name="P", quantity=quantity, unit_price="10.00")
        return order

    def cancel(self, order, role="attendant", reason="Cliente desistiu"):
        return self.clients[role].post(self.base + f"orders/{order.pk}/cancel/", {"reason": reason}, format="json")

    def drawer(self, opening="0.00", name="1"):
        terminal = CashTerminal.objects.create(branch=self.branch, name=name)
        return open_cash(branch=self.branch, user=self.users["cashier"], terminal_id=terminal.pk, opening_amount=Decimal(opening))

    def pay(self, amount, method="pix", session=None, **target):
        data = {"key": str(uuid.uuid4()), "method": method, "amount": amount}
        data.update({f"{kind}_id": str(value.pk) for kind, value in target.items()})
        if session:
            data["cash_session_id"] = str(session.pk)
        result = self.clients["cashier"].post(self.base + "payments/", data, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        return Payment.objects.get(pk=result.data["id"])

    def reverse(self, payment, amount, role="manager", session=None, key=None, reason="Lançamento errado"):
        data = {"key": str(key or uuid.uuid4()), "amount": amount, "reason": reason}
        if session:
            data["cash_session_id"] = str(session.pk)
        return self.clients[role].post(self.base + f"payments/{payment.pk}/reversals/", data, format="json")

    def balance(self, kind, target):
        return self.clients["cashier"].get(self.base + f"finance/{kind}/{target.pk}/balance/").data


class OrderCancellationTests(Scenario):
    def test_seller_cancels_pending_order_and_keeps_history(self):
        order = self.order()
        result = self.cancel(order, reason="  Cliente desistiu  ")
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.data["production_status"], "cancelled")
        self.assertEqual(result.data["cancellation_reason"], "Cliente desistiu")
        self.assertEqual(result.data["cancelled_by_name"], "attendant")
        self.assertTrue(result.data["cancelled_at"])
        self.assertEqual(order.items.count(), 1)
        queue = self.clients["kitchen"].get(self.base + "production/")
        self.assertEqual(queue.data["count"], 0)

    def test_repeating_keeps_the_first_record(self):
        order = self.order()
        first = self.cancel(order)
        again = self.cancel(order, role="manager", reason="Outro motivo")
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.data["cancelled_at"], first.data["cancelled_at"])
        self.assertEqual(again.data["cancellation_reason"], "Cliente desistiu")

    def test_reason_is_required(self):
        order = self.order()
        for reason in ("", "   ", "x" * 251):
            self.assertEqual(self.cancel(order, reason=reason).status_code, 400)
        order.refresh_from_db()
        self.assertEqual(order.production_status, "pending")

    def test_started_or_ready_order_needs_management(self):
        for state in ("preparing", "ready"):
            order = self.order(state)
            for role in ("attendant", "cashier", "kitchen", "courier"):
                self.assertEqual(self.cancel(order, role=role).status_code, 403, (state, role))
            self.assertEqual(self.cancel(order, role="manager").status_code, 200)
        self.assertEqual(self.cancel(self.order("ready"), role="owner").status_code, 200)

    def test_kitchen_cannot_cancel_even_a_pending_order(self):
        self.assertEqual(self.cancel(self.order(), role="kitchen").status_code, 403)

    def test_delivered_and_foreign_orders_are_refused(self):
        self.assertEqual(self.cancel(self.order("completed"), role="owner").status_code, 400)
        self.assertEqual(self.cancel(self.order(branch=self.other), role="owner").status_code, 404)

    def test_cancelled_order_cannot_move_forward(self):
        order = self.order()
        self.cancel(order)
        production = self.clients["kitchen"].patch(self.base + f"production/{order.pk}/", {"production_status": "preparing"}, format="json")
        self.assertEqual(production.status_code, 400)
        self.assertEqual(self.clients["attendant"].post(self.base + f"orders/{order.pk}/complete/").status_code, 400)

    def test_paid_order_needs_reversal_first(self):
        order = self.order()
        payment = self.pay("10.00", order=order)
        refused = self.cancel(order)
        self.assertEqual(refused.status_code, 400)
        self.assertIn("estorno", refused.data[0])
        self.assertEqual(self.reverse(payment, "4.00").status_code, 201)
        self.assertEqual(self.cancel(order).status_code, 400)
        self.assertEqual(self.reverse(payment, "6.00").status_code, 201)
        self.assertEqual(self.cancel(order).status_code, 200)

    def test_tab_only_blocks_what_would_be_left_over(self):
        tab = Tab.objects.create(branch=self.branch, opened_by=self.users["attendant"])
        first, second = self.order(tab=tab), self.order(tab=tab, quantity=2)
        payment = self.pay("15.00", tab=tab)
        refused = self.cancel(second)
        self.assertEqual(refused.status_code, 400)
        self.assertIn("R$ 5,00", refused.data[0])
        self.assertEqual(self.reverse(payment, "5.00").status_code, 201)
        self.assertEqual(self.cancel(second).status_code, 200)
        self.assertEqual(self.balance("tab", tab), {"total": "10.00", "paid": "10.00", "balance": "0.00"})
        first.production_status = "completed"
        first.save(update_fields=["production_status"])
        self.assertEqual(self.clients["cashier"].post(self.base + f"tabs/{tab.pk}/close/").status_code, 200)
        self.assertEqual(self.reverse(payment, "1.00").status_code, 400)


class PaymentReversalTests(Scenario):
    def test_only_management_reverses(self):
        payment = self.pay("10.00", order=self.order())
        for role in ("cashier", "attendant", "kitchen", "courier"):
            self.assertEqual(self.reverse(payment, "10.00", role=role).status_code, 403, role)
        self.assertEqual(self.reverse(payment, "10.00", role="owner").status_code, 201)

    def test_original_stays_and_balance_reopens(self):
        order = self.order()
        payment = self.pay("10.00", order=order)
        self.assertEqual(self.reverse(payment, "3.00").status_code, 201)
        payment.refresh_from_db()
        self.assertEqual(payment.amount, Decimal("10.00"))
        self.assertEqual(self.balance("order", order)["balance"], "3.00")
        listed = self.clients["cashier"].get(self.base + "payments/", {"order": str(order.pk)}).data["results"][0]
        self.assertEqual(listed["reversible_amount"], "7.00")
        self.assertEqual(listed["reversals"][0]["reason"], "Lançamento errado")
        self.pay("3.00", order=order)

    def test_cannot_reverse_more_than_was_paid(self):
        payment = self.pay("10.00", order=self.order())
        self.assertEqual(self.reverse(payment, "10.01").status_code, 400)
        self.assertEqual(self.reverse(payment, "6.00").status_code, 201)
        self.assertEqual(self.reverse(payment, "4.01").status_code, 400)
        self.assertEqual(self.reverse(payment, "0.00").status_code, 400)
        self.assertEqual(self.reverse(payment, "1.00", reason=" ").status_code, 400)

    def test_retry_does_not_duplicate(self):
        payment = self.pay("10.00", order=self.order())
        key = uuid.uuid4()
        self.assertEqual(self.reverse(payment, "2.00", key=key).status_code, 201)
        self.assertEqual(self.reverse(payment, "2.00", key=key).status_code, 200)
        self.assertEqual(self.reverse(payment, "3.00", key=key).status_code, 400)
        self.assertEqual(PaymentReversal.objects.count(), 1)

    def test_cash_leaves_the_drawer_that_returns_it(self):
        session = self.drawer("5.00")
        payment = self.pay("10.00", method="cash", session=session, order=self.order())
        self.assertEqual(self.reverse(payment, "4.00").status_code, 400)
        self.assertEqual(self.reverse(payment, "4.00", session=session).status_code, 201)
        self.assertEqual(cash_expected(session), Decimal("11.00"))
        summary = self.clients["manager"].get(self.base + f"cash/sessions/{session.pk}/summary/").data
        self.assertEqual(summary["received_by_method"], {"cash": "10.00"})
        self.assertEqual(summary["reversed_by_method"], {"cash": "4.00"})
        self.assertEqual(summary["expected_cash"], "11.00")

    def test_closed_drawer_is_not_rewritten(self):
        old = self.drawer("0.00")
        payment = self.pay("10.00", method="cash", session=old, order=self.order())
        close_cash(branch=self.branch, user=self.users["cashier"], session_id=old.pk, counted_amount=Decimal("10.00"))
        self.assertEqual(self.reverse(payment, "10.00", session=old).status_code, 400)
        empty = self.drawer("0.00", name="2")
        self.assertEqual(self.reverse(payment, "10.00", session=empty).status_code, 400)
        funded = self.drawer("20.00", name="3")
        self.assertEqual(self.reverse(payment, "10.00", session=funded).status_code, 201)
        old.refresh_from_db()
        self.assertEqual(old.expected_amount, Decimal("10.00"))
        self.assertEqual(cash_expected(old), Decimal("10.00"))
        self.assertEqual(cash_expected(funded), Decimal("10.00"))

    def test_card_reversal_does_not_touch_the_drawer(self):
        session = self.drawer("5.00")
        payment = self.pay("10.00", method="credit", session=session, order=self.order())
        self.assertEqual(self.reverse(payment, "10.00", session=session).status_code, 201)
        self.assertEqual(cash_expected(session), Decimal("5.00"))

    def test_foreign_payment_is_hidden(self):
        order = self.order(branch=self.other)
        payment = Payment.objects.create(branch=self.other, order=order, method="pix", amount="10.00",
            idempotency_key=uuid.uuid4(), recorded_by=self.users["cashier"])
        self.assertEqual(self.reverse(payment, "1.00", role="owner").status_code, 404)


class KitchenNoticeTests(Scenario):
    def notices(self, role="kitchen"):
        return self.clients[role].get(self.base + "production/", {"cancelled": "1"})

    def test_cancellation_is_announced_with_the_stage_it_was_in(self):
        order = self.order("preparing")
        order.preparation_started_at = timezone.now()
        order.save(update_fields=["preparation_started_at"])
        self.cancel(order, role="manager")
        result = self.notices()
        self.assertEqual(result.data["count"], 1)
        notice = result.data["results"][0]
        self.assertEqual(notice["id"], str(order.pk))
        self.assertEqual(notice["cancellation_reason"], "Cliente desistiu")
        self.assertTrue(notice["preparation_started_at"])
        self.assertIsNone(notice["ready_at"])
        self.assertEqual(self.clients["kitchen"].get(self.base + "production/").data["count"], 0)

    def test_notice_expires_and_ignores_what_already_left_the_kitchen(self):
        old, gone, recent = self.order(), self.order("ready"), self.order()
        gone.dispatched_at = timezone.now()
        gone.save(update_fields=["dispatched_at"])
        for order in (old, gone, recent):
            self.assertEqual(self.cancel(order, role="manager").status_code, 200)
        Order.objects.filter(pk=old.pk).update(cancelled_at=timezone.now() - timedelta(minutes=16))
        self.assertEqual([item["id"] for item in self.notices().data["results"]], [str(recent.pk)])

    def test_notice_respects_branch_and_production_permission(self):
        foreign = self.order(branch=self.other)
        Order.objects.filter(pk=foreign.pk).update(production_status="cancelled", cancelled_at=timezone.now())
        self.assertEqual(self.notices().data["count"], 0)
        self.assertEqual(self.notices(role="attendant").status_code, 403)

    def test_starting_a_cancelled_order_says_it_was_cancelled(self):
        order = self.order()
        self.cancel(order)
        result = self.clients["kitchen"].patch(self.base + f"production/{order.pk}/", {"production_status": "preparing"}, format="json")
        self.assertEqual(result.status_code, 400)
        self.assertIn("cancelado", str(result.data["production_status"]))

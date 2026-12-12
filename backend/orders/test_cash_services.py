import uuid
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from tenants.models import Company, Branch, Membership
from catalog.models import Category, Product
from .models import CashTerminal, CashMovement, Order, OrderItem, Payment
from .services import record_payment
from .cash_services import open_cash, move_cash, close_cash, cash_expected


class CashServiceTests(TestCase):
    def setUp(self):
        company = Company.objects.create(name="A")
        self.branch = Branch.objects.create(company=company, name="Main")
        self.user = get_user_model().objects.create_user(username="cashier")
        Membership.objects.create(user=self.user, branch=self.branch, role=Membership.Role.CASHIER)
        self.terminal = CashTerminal.objects.create(branch=self.branch, name="1")
        self.session = self.open()
        self.order = Order.objects.create(branch=self.branch, created_by=self.user,
            channel=Order.Channel.CASHIER, modality=Order.Modality.PICKUP,
            idempotency_key=uuid.uuid4(), request_hash="0"*64)
        product = Product.objects.create(category=Category.objects.create(company=company, name="C"), name="P", price="100.00")
        OrderItem.objects.create(order=self.order, product=product, product_name="P", quantity=1, unit_price="100.00")

    def open(self):
        return open_cash(branch=self.branch, user=self.user, terminal_id=self.terminal.pk, opening_amount=Decimal("50.00"))

    def pay(self, amount, method, **kwargs):
        data = dict(branch=self.branch, user=self.user, key=uuid.uuid4(), method=method,
                    amount=Decimal(amount), order_id=self.order.pk, cash_session_id=self.session.pk)
        data.update(kwargs)
        return record_payment(**data)

    def move(self, amount, kind, **kwargs):
        data = dict(branch=self.branch, user=self.user, session_id=self.session.pk,
                    kind=kind, amount=Decimal(amount), reason="Teste", key=uuid.uuid4())
        data.update(kwargs)
        return move_cash(**data)

    def close(self, counted="50.00"):
        return close_cash(branch=self.branch, user=self.user, session_id=self.session.pk, counted_amount=Decimal(counted))

    def test_duplicate_open_rejected(self):
        with self.assertRaises(ValidationError):
            self.open()

    def test_cash_receipts_and_non_cash_reconciliation(self):
        self.pay("30.00", Payment.Method.CASH)
        self.pay("20.00", Payment.Method.PIX)
        self.pay("10.00", Payment.Method.CREDIT)
        self.move("10.00", CashMovement.Kind.SUPPLY)
        self.move("15.00", CashMovement.Kind.WITHDRAWAL)
        self.assertEqual(cash_expected(self.session), Decimal("75.00"))
        closed = self.close("74.00")
        self.assertEqual(closed.expected_amount, Decimal("75.00"))
        self.assertEqual(closed.counted_amount, Decimal("74.00"))

    def test_withdrawal_cannot_exceed_drawer(self):
        with self.assertRaises(ValidationError):
            self.move("51.00", CashMovement.Kind.WITHDRAWAL)
        self.pay("10.00", Payment.Method.CASH)
        self.move("60.00", CashMovement.Kind.WITHDRAWAL)
        self.assertEqual(cash_expected(self.session), Decimal("0.00"))

    def test_movement_retry(self):
        key = uuid.uuid4()
        first, created = self.move("10.00", CashMovement.Kind.SUPPLY, key=key)
        second, repeated = self.move("10.00", CashMovement.Kind.SUPPLY, key=key)
        self.assertTrue(created)
        self.assertFalse(repeated)
        self.assertEqual(first.pk, second.pk)
        with self.assertRaises(ValidationError):
            self.move("11.00", CashMovement.Kind.SUPPLY, key=key)

    def test_closed_session_rejects_new_activity(self):
        key = uuid.uuid4()
        first, _ = self.pay("10.00", Payment.Method.CASH, key=key)
        self.close("60.00")
        second, created = self.pay("10.00", Payment.Method.CASH, key=key)
        self.assertFalse(created)
        self.assertEqual(first.pk, second.pk)
        with self.assertRaises(ValidationError):
            self.pay("10.00", Payment.Method.CASH)
        with self.assertRaises(ValidationError):
            self.move("5.00", CashMovement.Kind.SUPPLY)
        self.assertEqual(self.close("60.00").expected_amount, Decimal("60.00"))

    def test_other_operator_denied(self):
        other = get_user_model().objects.create_user(username="other")
        Membership.objects.create(user=other, branch=self.branch, role=Membership.Role.CASHIER)
        with self.assertRaises(PermissionDenied):
            self.pay("5.00", Payment.Method.CASH, user=other)
        with self.assertRaises(PermissionDenied):
            self.move("5.00", CashMovement.Kind.SUPPLY, user=other)

    def test_foreign_session_rejected(self):
        other = Branch.objects.create(company=Company.objects.create(name="B"), name="Main")
        Membership.objects.create(user=self.user, branch=other, role=Membership.Role.CASHIER)
        terminal = CashTerminal.objects.create(branch=other, name="1")
        session = open_cash(branch=other, user=self.user, terminal_id=terminal.pk, opening_amount=Decimal("0.00"))
        with self.assertRaises(ValidationError):
            self.pay("5.00", Payment.Method.CASH, cash_session_id=session.pk)

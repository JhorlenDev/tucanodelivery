import uuid
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from tenants.models import Company, Branch, Membership
from catalog.models import Category, Product
from .models import Tab, Order, OrderItem, Payment
from .services import record_payment, close_tab, payment_balance


class PaymentServiceTests(TestCase):
    def setUp(self):
        company = Company.objects.create(name="A")
        self.branch = Branch.objects.create(company=company, name="Main")
        self.user = get_user_model().objects.create_user(username="cashier")
        self.membership = Membership.objects.create(user=self.user, branch=self.branch, role=Membership.Role.CASHIER)
        self.tab = Tab.objects.create(branch=self.branch, opened_by=self.user)
        self.order = Order.objects.create(branch=self.branch, tab=self.tab, created_by=self.user,
            channel=Order.Channel.CASHIER, modality=Order.Modality.PICKUP,
            idempotency_key=uuid.uuid4(), request_hash="0"*64,
            production_status=Order.Production.COMPLETED)
        product = Product.objects.create(category=Category.objects.create(company=company, name="C"), name="P", price="20.00")
        OrderItem.objects.create(order=self.order, product=product, product_name="P", quantity=1, unit_price="20.00")

    def pay(self, amount, **kwargs):
        data = dict(branch=self.branch, user=self.user, key=uuid.uuid4(),
                    method=Payment.Method.PIX, amount=Decimal(amount), tab_id=self.tab.pk)
        data.update(kwargs)
        return record_payment(**data)

    def close(self):
        return close_tab(branch=self.branch, user=self.user, tab_id=self.tab.pk)

    def test_split_payment_and_close(self):
        self.pay("7.50")
        self.assertEqual(payment_balance(self.tab)["balance"], Decimal("12.50"))
        with self.assertRaises(ValidationError):
            self.close()
        self.pay("12.50", method=Payment.Method.CASH)
        self.assertEqual(self.close().status, Tab.Status.CLOSED)
        self.assertEqual(self.close().status, Tab.Status.CLOSED)

    def test_retry_and_conflicting_key(self):
        key = uuid.uuid4()
        first, created = self.pay("5.00", key=key)
        second, repeated = self.pay("5.00", key=key)
        self.assertTrue(created)
        self.assertFalse(repeated)
        self.assertEqual(first.pk, second.pk)
        with self.assertRaises(ValidationError):
            self.pay("6.00", key=key)

    def test_overpayment_and_zero(self):
        for amount in ("21.00", "0.00", "-1.00"):
            with self.assertRaises(ValidationError):
                self.pay(amount)
        self.assertEqual(Payment.objects.count(), 0)

    def test_unfinished_order_blocks_closure(self):
        self.order.production_status = Order.Production.PREPARING
        self.order.save(update_fields=["production_status"])
        self.pay("20.00")
        with self.assertRaises(ValidationError):
            self.close()

    def test_foreign_tab_and_attendant_denied(self):
        other = Branch.objects.create(company=Company.objects.create(name="B"), name="Main")
        foreign = Tab.objects.create(branch=other, opened_by=self.user)
        with self.assertRaises(ValidationError):
            self.pay("5.00", tab_id=foreign.pk)
        self.membership.role = Membership.Role.ATTENDANT
        self.membership.save()
        with self.assertRaises(PermissionDenied):
            self.pay("5.00")

    def test_standalone_order_payment(self):
        self.order.tab = None
        self.order.save(update_fields=["tab"])
        self.pay("20.00", tab_id=None, order_id=self.order.pk)
        self.assertEqual(payment_balance(self.order)["balance"], Decimal("0.00"))

    def test_tab_order_cannot_be_paid_twice_by_separate_target(self):
        with self.assertRaises(ValidationError):
            self.pay("5.00", tab_id=None, order_id=self.order.pk)

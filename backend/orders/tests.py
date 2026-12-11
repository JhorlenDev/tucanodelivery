import uuid
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from tenants.models import Company, Branch
from catalog.models import Category, Product
from .models import ServiceTable, Tab, Order, OrderItem

class OrderModelTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="A")
        self.branch = Branch.objects.create(company=self.company, name="Main")
        self.user = get_user_model().objects.create_user(username="operator")
        self.table = ServiceTable.objects.create(branch=self.branch, name="1")
        self.tab = Tab.objects.create(branch=self.branch, table=self.table, opened_by=self.user)
        self.product = Product.objects.create(category=Category.objects.create(company=self.company, name="C"), name="P", price="12.50")

    def order(self, **kwargs):
        data = dict(branch=self.branch, tab=self.tab, created_by=self.user,
                    channel=Order.Channel.ATTENDANT, modality=Order.Modality.TABLE,
                    idempotency_key=uuid.uuid4(), request_hash="0"*64)
        data.update(kwargs)
        return Order.objects.create(**data)

    def test_multiple_tabs_and_orders(self):
        Tab.objects.create(branch=self.branch, table=self.table, opened_by=self.user)
        self.order()
        self.order()
        self.assertEqual(self.table.tabs.count(), 2)
        self.assertEqual(self.tab.orders.count(), 2)

    def test_duplicate_request_rejected(self):
        first = self.order()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.order(idempotency_key=first.idempotency_key)

    def test_quantity_must_be_positive(self):
        order = self.order()
        with self.assertRaises(IntegrityError), transaction.atomic():
            OrderItem.objects.create(order=order, product=self.product, product_name="P", quantity=0, unit_price="12.50")

    def test_price_snapshot_survives_catalog_change(self):
        item = OrderItem.objects.create(order=self.order(), product=self.product, product_name="P", quantity=1, unit_price="12.50")
        self.product.price = "20.00"
        self.product.save()
        item.refresh_from_db()
        self.assertEqual(str(item.unit_price), "12.50")

    def test_channel_and_modality_independent(self):
        order = self.order(tab=None, channel=Order.Channel.WEB, modality=Order.Modality.PICKUP)
        self.assertEqual(order.production_status, Order.Production.PENDING)
        self.assertIsNone(order.tab)

from decimal import Decimal
from rest_framework import serializers
from .models import ServiceTable, Tab, Order, OrderItem
from .services import order_total

class TableSerializer(serializers.ModelSerializer):
    active = serializers.BooleanField(default=True)

    class Meta:
        model = ServiceTable
        fields = ("id", "name", "active")

class OpenTabSerializer(serializers.Serializer):
    table_id = serializers.UUIDField(required=False, allow_null=True)
    label = serializers.CharField(max_length=100, required=False, allow_blank=True)

class TabSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tab
        fields = ("id", "table", "label", "status", "opened_at")

class ItemInput(serializers.Serializer):
    product = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))
    options = serializers.ListField(child=serializers.UUIDField(), required=False, default=list, max_length=100)
    note = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")

class OrderInput(serializers.Serializer):
    key = serializers.UUIDField()
    channel = serializers.ChoiceField(choices=[Order.Channel.CASHIER, Order.Channel.ATTENDANT])
    modality = serializers.ChoiceField(choices=Order.Modality.choices)
    tab_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    items = ItemInput(many=True, allow_empty=False, max_length=100)

class ItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ("id", "product", "product_name", "quantity", "unit_price", "note", "options_snapshot")

class OrderSerializer(serializers.ModelSerializer):
    items = ItemSerializer(many=True, read_only=True)
    total = serializers.SerializerMethodField()
    company_name = serializers.CharField(source="branch.company.name", read_only=True)
    branch_name = serializers.CharField(source="branch.name", read_only=True)
    table_name = serializers.SerializerMethodField()
    account_label = serializers.SerializerMethodField()

    def get_total(self, obj):
        return str(order_total(obj))

    def get_table_name(self, obj):
        return obj.tab.table.name if obj.tab_id and obj.tab.table_id else None

    def get_account_label(self, obj):
        return obj.tab.label if obj.tab_id else None

    class Meta:
        model = Order
        fields = ("id", "tab", "channel", "modality", "production_status", "created_at", "items", "total", "company_name", "branch_name", "table_name", "account_label")

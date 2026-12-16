import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from catalog.models import Category, Product
from tenants.models import Branch, Company, Membership

from .models import CashTerminal, ServiceTable


class ServicePointTests(TestCase):
    """Edição e desativação de mesas e terminais."""

    def setUp(self):
        self.branch = Branch.objects.create(company=Company.objects.create(name="A"), name="Centro")
        self.other = Branch.objects.create(company=Company.objects.create(name="B"), name="Centro")
        self.client = APIClient()
        self.sign_in("dono", Membership.Role.OWNER)
        self.base = f"/api/v1/service/{self.branch.pk}/"
        self.table = ServiceTable.objects.create(branch=self.branch, name="Mesa 1")
        self.terminal = CashTerminal.objects.create(branch=self.branch, name="Caixa 1")
        category = Category.objects.create(company=self.branch.company, name="Cardápio")
        self.product = Product.objects.create(category=category, name="Pastel", price="10.00")
        self.table_url = f"{self.base}tables/{self.table.pk}/"
        self.terminal_url = f"{self.base}cash/terminals/{self.terminal.pk}/"

    def sign_in(self, username, role, branch=None):
        user, _ = get_user_model().objects.get_or_create(username=username)
        Membership.objects.get_or_create(user=user, branch=branch or self.branch, role=role)
        self.client.force_authenticate(user)
        return user

    def patch(self, url, **data):
        return self.client.patch(url, data, format="json")

    def table_order(self):
        return self.client.post(self.base + "orders/", {
            "key": str(uuid.uuid4()), "channel": "cashier", "modality": "table", "table_id": str(self.table.pk),
            "items": [{"product": str(self.product.pk), "quantity": "1"}],
        }, format="json")

    def open_cash(self):
        return self.client.post(self.base + "cash/sessions/", {"terminal_id": str(self.terminal.pk), "opening_amount": "0"}, format="json")

    def listed(self, path):
        return {item["name"]: (item["active"], item["in_use"]) for item in self.client.get(self.base + path).data["results"]}

    def test_rename(self):
        for url, model, pk in ((self.table_url, ServiceTable, self.table.pk), (self.terminal_url, CashTerminal, self.terminal.pk)):
            response = self.patch(url, name="  Varanda  ")
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual((response.data["name"], response.data["active"]), ("Varanda", True))
            self.assertEqual(model.objects.get(pk=pk).name, "Varanda")

    def test_name_must_be_filled_and_unique_in_the_branch(self):
        ServiceTable.objects.create(branch=self.branch, name="Mesa 2", active=False)
        CashTerminal.objects.create(branch=self.branch, name="Caixa 2")
        for url, taken in ((self.table_url, "Mesa 2"), (self.terminal_url, "Caixa 2")):
            self.assertEqual(self.patch(url, name=taken).status_code, 400)
            self.assertEqual(self.patch(url, name="   ").status_code, 400)
            self.assertEqual(self.patch(url, name="x" * 81).status_code, 400)
        ServiceTable.objects.create(branch=self.other, name="Mesa 9")
        self.assertEqual(self.patch(self.table_url, name="Mesa 9").status_code, 200)

    def test_deactivated_table_takes_no_orders_until_reactivated(self):
        self.assertEqual(self.patch(self.table_url, active=False).status_code, 200)
        self.assertEqual(self.listed("tables/"), {"Mesa 1": (False, False)})
        self.assertEqual(self.table_order().status_code, 400)
        self.assertEqual(self.client.post(self.base + "tabs/", {"table_id": str(self.table.pk)}, format="json").status_code, 400)
        self.assertEqual(self.patch(self.table_url, active=True).status_code, 200)
        self.assertEqual(self.table_order().status_code, 201)

    def test_deactivated_terminal_does_not_open_until_reactivated(self):
        self.assertEqual(self.patch(self.terminal_url, active=False).status_code, 200)
        self.assertEqual(self.open_cash().status_code, 400)
        self.assertEqual(self.patch(self.terminal_url, active=True).status_code, 200)
        self.assertEqual(self.open_cash().status_code, 201)

    def test_table_with_open_account_cannot_be_deactivated(self):
        self.assertEqual(self.table_order().status_code, 201)
        self.assertEqual(self.listed("tables/"), {"Mesa 1": (True, True)})
        response = self.patch(self.table_url, name="Outro nome", active=False)
        self.assertEqual(response.status_code, 400)
        self.assertIn("conta aberta", str(response.data))
        self.table.refresh_from_db()
        self.assertEqual((self.table.name, self.table.active), ("Mesa 1", True))
        # Renomear continua permitido.
        self.assertEqual(self.patch(self.table_url, name="Varanda").status_code, 200)

    def test_terminal_with_open_session_cannot_be_deactivated(self):
        session = self.open_cash().data["id"]
        self.assertEqual(self.listed("cash/terminals/"), {"Caixa 1": (True, True)})
        response = self.patch(self.terminal_url, active=False)
        self.assertEqual(response.status_code, 400)
        self.assertIn("caixa aberto", str(response.data))
        closed = self.client.post(f"{self.base}cash/sessions/{session}/close/", {"counted_amount": "0"}, format="json")
        self.assertEqual(closed.status_code, 200, closed.data)
        self.assertEqual(self.patch(self.terminal_url, active=False).status_code, 200)
        self.assertEqual(self.listed("cash/terminals/"), {"Caixa 1": (False, False)})

    def test_only_management_changes_them(self):
        for username, role, expected in (("gerente", Membership.Role.MANAGER, 200), ("caixa", Membership.Role.CASHIER, 403),
                                         ("atendente", Membership.Role.ATTENDANT, 403), ("cozinha", Membership.Role.KITCHEN, 403)):
            self.sign_in(username, role)
            for url in (self.table_url, self.terminal_url):
                self.assertEqual(self.patch(url, active=True).status_code, expected, (username, url))

    def test_other_company_cannot_reach_them(self):
        self.sign_in("outro", Membership.Role.OWNER, self.other)
        other_base = f"/api/v1/service/{self.other.pk}/"
        for url in (self.table_url, self.terminal_url,
                    f"{other_base}tables/{self.table.pk}/", f"{other_base}cash/terminals/{self.terminal.pk}/"):
            self.assertEqual(self.patch(url, name="Invadido", active=False).status_code, 404, url)
        self.table.refresh_from_db()
        self.terminal.refresh_from_db()
        self.assertEqual((self.table.name, self.table.active, self.terminal.name, self.terminal.active), ("Mesa 1", True, "Caixa 1", True))

    def test_nothing_is_deleted(self):
        for url in (self.table_url, self.terminal_url):
            self.assertEqual(self.client.delete(url).status_code, 405)

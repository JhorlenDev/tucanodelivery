import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from tenants.models import Branch, Company, Membership

from .models import Category, Product


class CategoryEditingTests(TestCase):
    """Renomear, arquivar e reativar categorias."""

    def setUp(self):
        self.branch = Branch.objects.create(company=Company.objects.create(name="A"), name="Centro")
        self.other = Branch.objects.create(company=Company.objects.create(name="B"), name="Centro")
        self.client = APIClient()
        self.sign_in("dono", Membership.Role.OWNER)
        self.category = Category.objects.create(company=self.branch.company, name="Bebidas")
        self.product = Product.objects.create(category=self.category, name="Suco", price="7.00")
        self.url = f"/api/v1/catalog/{self.branch.pk}/categories/{self.category.pk}/"

    def sign_in(self, username, role, branch=None):
        user, _ = get_user_model().objects.get_or_create(username=username)
        Membership.objects.get_or_create(user=user, branch=branch or self.branch, role=role)
        self.client.force_authenticate(user)

    def patch(self, url=None, **data):
        return self.client.patch(url or self.url, data, format="json")

    def sell(self):
        return self.client.post(f"/api/v1/service/{self.branch.pk}/orders/", {
            "key": str(uuid.uuid4()), "channel": "cashier", "modality": "takeaway",
            "items": [{"product": str(self.product.pk), "quantity": "1"}],
        }, format="json")

    def test_rename_keeps_the_products(self):
        response = self.patch(name="  Sucos  ")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual((response.data["name"], response.data["active"]), ("Sucos", True))
        self.product.refresh_from_db()
        self.assertEqual(self.product.category.name, "Sucos")

    def test_name_must_be_filled_and_unique_in_the_company(self):
        Category.objects.create(company=self.branch.company, name="Pastéis", active=False)
        Category.objects.create(company=self.other.company, name="Doces")
        for name in ("Pastéis", "   ", "x" * 121):
            self.assertEqual(self.patch(name=name).status_code, 400, name)
        self.assertEqual(self.patch(name="Bebidas").status_code, 200)
        self.assertEqual(self.patch(name="Doces").status_code, 200)

    def test_archived_category_takes_its_products_off_sale_until_reactivated(self):
        self.assertEqual(self.patch(active=False).status_code, 200)
        self.assertEqual(self.sell().status_code, 400)
        # O produto em si não muda: volta como estava.
        self.product.refresh_from_db()
        self.assertTrue(self.product.active)
        self.assertEqual(self.patch(active=True).status_code, 200)
        self.assertEqual(self.sell().status_code, 201)

    def test_archived_category_takes_no_new_products(self):
        self.patch(active=False)
        response = self.client.post(f"/api/v1/catalog/{self.branch.pk}/products/", {
            "category": str(self.category.pk), "name": "Novo", "price": "5.00",
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def move(self, category, **extra):
        url = f"/api/v1/catalog/{self.branch.pk}/products/{self.product.pk}/"
        return self.patch(url, category=str(category.pk), **extra)

    def test_product_moves_to_another_category(self):
        target = Category.objects.create(company=self.branch.company, name="Sobremesas")
        self.sell()
        response = self.move(target)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(str(response.data["category"]), str(target.pk))
        # A venda anterior não muda, e o produto segue vendável.
        orders = self.client.get(f"/api/v1/service/{self.branch.pk}/orders/").data["results"]
        self.assertEqual([item["product_name"] for item in orders[0]["items"]], ["Suco"])
        self.assertEqual(self.sell().status_code, 201)

    def test_product_cannot_move_to_archived_or_foreign_category(self):
        archived = Category.objects.create(company=self.branch.company, name="Antigas", active=False)
        foreign = Category.objects.create(company=self.other.company, name="Alheia")
        for target in (archived, foreign):
            self.assertEqual(self.move(target).status_code, 400, target.name)
        self.product.refresh_from_db()
        self.assertEqual(self.product.category, self.category)

    def test_moving_out_of_an_archived_category_puts_the_product_back_on_sale(self):
        target = Category.objects.create(company=self.branch.company, name="Sobremesas")
        self.patch(active=False)
        url = f"/api/v1/catalog/{self.branch.pk}/products/{self.product.pk}/"
        # Sem trocar de categoria, o resto continua editável.
        self.assertEqual(self.patch(url, price="8.00").status_code, 200)
        self.assertEqual(self.sell().status_code, 400)
        self.assertEqual(self.move(target).status_code, 200)
        self.assertEqual(self.sell().status_code, 201)

    def test_only_management_changes_categories(self):
        for username, role, expected in (("gerente", Membership.Role.MANAGER, 200), ("caixa", Membership.Role.CASHIER, 403),
                                         ("atendente", Membership.Role.ATTENDANT, 403), ("cozinha", Membership.Role.KITCHEN, 403)):
            self.sign_in(username, role)
            self.assertEqual(self.patch(active=True).status_code, expected, username)

    def test_other_company_cannot_reach_it(self):
        self.sign_in("outro", Membership.Role.OWNER, self.other)
        for url in (self.url, f"/api/v1/catalog/{self.other.pk}/categories/{self.category.pk}/"):
            self.assertEqual(self.patch(url, name="Invadida", active=False).status_code, 404, url)
        self.category.refresh_from_db()
        self.assertEqual((self.category.name, self.category.active), ("Bebidas", True))

    def test_nothing_is_deleted(self):
        self.assertEqual(self.client.delete(self.url).status_code, 405)

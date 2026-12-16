import uuid
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from catalog.models import Category, Product
from .models import Company, Branch, Membership
from .access import accessible_branches, has_branch_role

class TenantIsolationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="attendant")
        self.a = Branch.objects.create(company=Company.objects.create(name="A"), name="Main")
        self.b = Branch.objects.create(company=Company.objects.create(name="B"), name="Main")
        Membership.objects.create(user=self.user, branch=self.a, role=Membership.Role.ATTENDANT)

    def test_only_assigned_branch(self):
        self.assertEqual(list(accessible_branches(self.user)), [self.a])
        self.assertFalse(has_branch_role(self.user, self.b.pk, [Membership.Role.ATTENDANT]))

    def test_cross_tenant_detail_is_hidden(self):
        client = APIClient()
        client.force_authenticate(self.user)
        self.assertEqual(client.get(f"/api/v1/branches/{self.b.pk}/").status_code, 404)
        self.assertEqual(client.get(f"/api/v1/branches/{self.a.pk}/").status_code, 200)

    def test_disabled_membership(self):
        Membership.objects.filter(user=self.user).update(active=False)
        self.assertFalse(accessible_branches(self.user).exists())

    def test_only_management_can_change_city_of_accessible_branch(self):
        client = APIClient()
        client.force_authenticate(self.user)
        url = f"/api/v1/branches/{self.a.pk}/"
        self.assertEqual(client.patch(url, {"city": "Cidade A"}, format="json").status_code, 403)
        self.assertEqual(client.patch(f"/api/v1/branches/{self.b.pk}/", {"city": "Cidade B"}, format="json").status_code, 404)
        self.a.refresh_from_db()
        self.b.refresh_from_db()
        self.assertEqual(self.a.city, "")
        self.assertEqual(self.b.city, "")
        Membership.objects.filter(user=self.user, branch=self.a).update(role=Membership.Role.MANAGER)
        result = client.patch(url, {"city": "Cidade A", "name": "Unidade Centro"}, format="json")
        self.assertEqual(result.status_code, 200, result.data)
        self.a.refresh_from_db()
        self.assertEqual(self.a.city, "Cidade A")
        self.assertEqual(self.a.name, "Unidade Centro")
        self.assertEqual(client.get(url).data["city"], "Cidade A")
        self.assertEqual(client.get("/api/v1/branches/").data[0]["city"], "Cidade A")

    def test_only_owner_can_change_company_name(self):
        client = APIClient()
        client.force_authenticate(self.user)
        url = f"/api/v1/branches/{self.a.pk}/"
        Membership.objects.filter(user=self.user, branch=self.a).update(role=Membership.Role.MANAGER)
        self.assertEqual(client.patch(url, {"company_name": "Novo nome"}, format="json").status_code, 403)
        self.a.company.refresh_from_db()
        self.assertEqual(self.a.company.name, "A")

        Membership.objects.filter(user=self.user, branch=self.a).update(role=Membership.Role.OWNER)
        response = client.patch(url, {"company_name": "Novo nome"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.a.company.refresh_from_db()
        self.assertEqual(self.a.company.name, "Novo nome")

class TeamManagementTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="owner")
        self.branch = Branch.objects.create(company=Company.objects.create(name="A"), name="Matriz")
        self.other = Branch.objects.create(company=Company.objects.create(name="B"), name="Matriz")
        self.member = Membership.objects.create(user=self.owner, branch=self.branch, role=Membership.Role.OWNER)
        self.client = APIClient()
        self.client.force_authenticate(self.owner)
        self.url = f"/api/v1/branches/{self.branch.pk}/team/"
        self.payload = {"username": "ana", "name": "Ana Silva", "password": "Senha-de-teste-123!", "role": "attendant"}

    def test_owner_creates_named_employee_without_returning_password(self):
        result = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(result.data["name"], "Ana Silva")
        self.assertNotIn("password", result.data)
        employee = get_user_model().objects.get(username="ana")
        self.assertTrue(employee.check_password(self.payload["password"]))
        self.assertTrue(Membership.objects.filter(user=employee, branch=self.branch, role="attendant").exists())

    def test_nonmanager_and_foreign_branch_are_denied(self):
        self.member.role = Membership.Role.ATTENDANT
        self.member.save()
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, self.payload, format="json").status_code, 403)
        self.assertEqual(self.client.get(f"/api/v1/branches/{self.other.pk}/team/").status_code, 404)

    def test_manager_cannot_create_owner_or_manager(self):
        self.member.role = Membership.Role.MANAGER
        self.member.save()
        self.payload["role"] = "manager"
        self.assertEqual(self.client.post(self.url, self.payload, format="json").status_code, 403)
        self.payload["role"] = "owner"
        self.assertEqual(self.client.post(self.url, self.payload, format="json").status_code, 400)
        self.assertFalse(get_user_model().objects.filter(username="ana").exists())

    def test_weak_passwords_are_rejected(self):
        for password in ("1234567890", "password123", "anasilva2026"):
            self.payload.update(username="anasilva", password=password)
            result = self.client.post(self.url, self.payload, format="json")
            self.assertEqual(result.status_code, 400, password)
            self.assertIn("password", result.data)
        self.assertFalse(get_user_model().objects.filter(username="anasilva").exists())

    def test_duplicate_username_and_short_password_are_rejected(self):
        self.payload["username"] = "owner"
        self.assertEqual(self.client.post(self.url, self.payload, format="json").status_code, 400)
        self.payload.update(username="ana", password="short")
        self.assertEqual(self.client.post(self.url, self.payload, format="json").status_code, 400)
        self.assertEqual(Membership.objects.filter(branch=self.branch).count(), 1)

    def test_team_list_is_limited_to_selected_branch(self):
        foreign = get_user_model().objects.create_user(username="foreign")
        Membership.objects.create(user=foreign, branch=self.other, role=Membership.Role.ATTENDANT)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([entry["username"] for entry in response.data], ["owner"])

    def test_new_attendant_is_identified_on_their_order(self):
        result = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        employee = get_user_model().objects.get(username="ana")
        product = Product.objects.create(category=Category.objects.create(company=self.branch.company, name="Cardápio"), name="Produto", price="5.00")
        self.client.force_authenticate(employee)
        order = self.client.post(f"/api/v1/service/{self.branch.pk}/orders/", {
            "key": str(uuid.uuid4()), "channel": "attendant", "modality": "takeaway",
            "items": [{"product": str(product.pk), "quantity": "1"}],
        }, format="json")
        self.assertEqual(order.status_code, 201, order.data)
        self.assertEqual(order.data["created_by_name"], "Ana Silva")
        self.assertEqual(self.client.get(f"/api/v1/service/{self.other.pk}/orders/").status_code, 404)

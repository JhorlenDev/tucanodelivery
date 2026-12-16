from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import Branch, Company, Membership

PASSWORD = "Senha-antiga-123!"
NEW_PASSWORD = "Senha-nova-456!"


# Hasher rápido: aqui interessam as regras, não o custo da senha.
@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class TeamTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.branch = Branch.objects.create(company=Company.objects.create(name="A"), name="Matriz")
        self.other = Branch.objects.create(company=Company.objects.create(name="B"), name="Matriz")
        self.owner = self.person("dono", Membership.Role.OWNER)
        self.manager = self.person("gerente", Membership.Role.MANAGER)
        self.staff = self.person("ana", Membership.Role.ATTENDANT)
        self.client = APIClient()
        self.act_as(self.owner)

    def person(self, username, role, branch=None):
        user = get_user_model().objects.create_user(username=username, password=PASSWORD, first_name=username.title())
        return Membership.objects.create(user=user, branch=branch or self.branch, role=role)

    def act_as(self, member):
        self.client.force_authenticate(member.user)

    def url(self, member=None, suffix="", branch=None):
        base = f"/api/v1/branches/{(branch or self.branch).pk}/team/"
        return base + (f"{member.pk}/{suffix}" if member else "")

    def patch(self, member, **data):
        return self.client.patch(self.url(member), data, format="json")

    def password(self, member, password=NEW_PASSWORD, **data):
        return self.client.post(self.url(member, "password/"), {"password": password, **data}, format="json")

    def token(self, username, password=PASSWORD):
        return APIClient().post("/api/v1/auth/token/", {"username": username, "password": password}, format="json")

    def refresh(self, token):
        return APIClient().post("/api/v1/auth/refresh/", {"refresh": token}, format="json")


class TeamEditTests(TeamTestCase):
    def test_owner_renames_and_changes_role(self):
        response = self.patch(self.staff, name="  Ana Souza ", role="cashier")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual((response.data["name"], response.data["role"]), ("Ana Souza", "cashier"))
        self.staff.refresh_from_db()
        self.assertEqual((self.staff.role, self.staff.user.get_full_name()), ("cashier", "Ana Souza"))

    def test_list_tells_what_the_actor_may_do(self):
        flags = lambda: {row["username"]: (row["is_self"], row["can_edit_account"], row["can_manage_access"]) for row in self.client.get(self.url()).data}
        self.assertEqual(flags(), {"dono": (True, True, False), "gerente": (False, True, True), "ana": (False, True, True)})
        self.act_as(self.manager)
        self.assertEqual(flags(), {"dono": (False, False, False), "gerente": (True, True, False), "ana": (False, True, True)})

    def test_manager_cannot_touch_owner_or_another_manager(self):
        second = self.person("gerente2", Membership.Role.MANAGER)
        self.act_as(self.manager)
        for target in (self.owner, second):
            self.assertEqual(self.patch(target, active=False).status_code, 403)
            self.assertEqual(self.patch(target, role="kitchen").status_code, 403)
            self.assertEqual(self.patch(target, name="Outro").status_code, 403)
            self.assertEqual(self.password(target).status_code, 403)
            target.refresh_from_db()
            self.assertTrue(target.active)
            self.assertTrue(target.user.check_password(PASSWORD))

    def test_manager_cannot_promote_to_manager(self):
        self.act_as(self.manager)
        self.assertEqual(self.patch(self.staff, role="manager").status_code, 403)

    def test_second_owner_is_protected(self):
        second = self.person("socio", Membership.Role.OWNER)
        self.assertEqual(self.patch(second, active=False).status_code, 403)
        self.assertEqual(self.password(second).status_code, 403)

    def test_nobody_changes_own_access(self):
        for member in (self.owner, self.manager):
            self.act_as(member)
            self.assertEqual(self.patch(member, active=False).status_code, 403)
            self.assertEqual(self.patch(member, role="kitchen").status_code, 403)
            self.assertEqual(self.patch(member, name="Novo nome").status_code, 200)

    def test_owner_role_cannot_be_granted(self):
        self.assertEqual(self.patch(self.staff, role="owner").status_code, 400)

    def test_role_already_held_is_rejected(self):
        Membership.objects.create(user=self.staff.user, branch=self.branch, role=Membership.Role.CASHIER)
        response = self.patch(self.staff, role="cashier")
        self.assertEqual(response.status_code, 400)
        self.assertIn("role", response.data)

    def test_attendant_and_foreign_branch_are_denied(self):
        self.act_as(self.staff)
        self.assertEqual(self.patch(self.manager, active=False).status_code, 403)
        self.assertEqual(self.password(self.manager).status_code, 403)
        self.act_as(self.owner)
        foreign = self.person("bia", Membership.Role.ATTENDANT, self.other)
        # Vínculo de outra filial não existe para esta, nem pela própria URL.
        self.assertEqual(self.patch(foreign, active=False).status_code, 404)
        self.assertEqual(self.password(foreign).status_code, 404)
        self.assertEqual(self.client.patch(self.url(foreign, branch=self.other), {"active": False}, format="json").status_code, 404)


class TeamAccessTests(TeamTestCase):
    def test_disabled_employee_loses_access_at_once_and_can_return(self):
        session = self.token("ana").data
        employee = APIClient()
        employee.credentials(HTTP_AUTHORIZATION="Bearer " + session["access"])
        paths = [f"/api/v1/catalog/{self.branch.pk}/products/", f"/api/v1/service/{self.branch.pk}/orders/",
                 f"/api/v1/service/{self.branch.pk}/tabs/", f"/api/v1/service/{self.branch.pk}/tables/"]
        for path in paths:
            self.assertEqual(employee.get(path).status_code, 200, path)
        self.assertEqual(self.patch(self.staff, active=False).status_code, 200)
        for path in paths:
            self.assertEqual(employee.get(path).status_code, 404, path)
        self.assertEqual(employee.get("/api/v1/branches/").data, [])
        self.assertEqual(self.patch(self.staff, active=True).status_code, 200)
        self.assertEqual(employee.get(paths[0]).status_code, 200)


class TeamPasswordTests(TeamTestCase):
    def test_reset_replaces_password_and_ends_sessions(self):
        first = self.token("ana").data["refresh"]
        rotated = self.refresh(self.token("ana").data["refresh"]).data["refresh"]
        self.assertEqual(self.password(self.staff).status_code, 204)
        for token in (first, rotated):
            self.assertEqual(self.refresh(token).status_code, 401)
        self.assertEqual(self.token("ana").status_code, 401)
        self.assertEqual(self.token("ana", NEW_PASSWORD).status_code, 200)

    def test_weak_password_is_rejected(self):
        for password in ("curta", "1234567890", "password123"):
            response = self.password(self.staff, password)
            self.assertEqual(response.status_code, 400, password)
            self.assertIn("password", response.data)
        self.assertEqual(self.token("ana").status_code, 200)

    def test_own_password_needs_the_current_one(self):
        old = self.token("dono").data["refresh"]
        for data in ({}, {"current_password": "errada"}):
            response = self.password(self.owner, **data)
            self.assertEqual(response.status_code, 400)
            self.assertIn("current_password", response.data)
        response = self.password(self.owner, current_password=PASSWORD)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(self.refresh(old).status_code, 401)
        self.assertEqual(self.refresh(response.data["refresh"]).status_code, 200)

    def test_current_password_cannot_be_guessed_without_limit(self):
        for _ in range(10):
            self.assertEqual(self.password(self.owner, current_password="errada").status_code, 400)
        self.assertEqual(self.password(self.owner, current_password=PASSWORD).status_code, 429)

    def test_account_with_access_to_another_company_is_protected(self):
        Membership.objects.create(user=self.staff.user, branch=self.other, role=Membership.Role.OWNER)
        self.assertEqual(self.password(self.staff).status_code, 403)
        self.assertEqual(self.patch(self.staff, name="Tomada").status_code, 403)
        self.assertFalse(self.client.get(self.url()).data[0]["can_edit_account"])
        # O acesso a esta filial continua sendo decidido por quem a administra.
        self.assertEqual(self.patch(self.staff, active=False).status_code, 200)
        self.assertTrue(Membership.objects.get(user=self.staff.user, branch=self.other).active)

    def test_system_account_is_protected(self):
        get_user_model().objects.filter(pk=self.staff.user.pk).update(is_superuser=True)
        self.assertEqual(self.password(self.staff).status_code, 403)

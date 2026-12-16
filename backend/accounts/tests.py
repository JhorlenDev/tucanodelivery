from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from tenants.models import Branch, Company, Membership

class AuthenticationTests(TestCase):
    def test_login_and_me(self):
        user = get_user_model().objects.create_user(username="operator", password="test-password-123!", first_name="Ana")
        branch = Branch.objects.create(company=Company.objects.create(name="Tucano"), name="Centro")
        Membership.objects.create(user=user, branch=branch, role=Membership.Role.KITCHEN)
        client = APIClient()
        response = client.post("/api/v1/auth/token/", {"username": "operator", "password": "test-password-123!"})
        self.assertEqual(response.status_code, 200)
        client.credentials(HTTP_AUTHORIZATION="Bearer " + response.data["access"])
        me = client.get("/api/v1/auth/me/").data
        self.assertEqual(me["username"], "operator")
        self.assertEqual(me["display_name"], "Ana")
        self.assertEqual(me["memberships"], [{"branch": str(branch.pk), "role": "kitchen"}])

    def test_anonymous_denied(self):
        self.assertEqual(APIClient().get("/api/v1/auth/me/").status_code, 401)


# Hasher rápido: aqui interessa a contagem das tentativas, não o custo da senha.
@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class LoginThrottleTests(TestCase):
    URL = "/api/v1/auth/token/"

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        get_user_model().objects.create_user(username="operator", password="test-password-123!")
        self.client = APIClient()

    def login(self, username="operator", password="errada", **headers):
        return self.client.post(self.URL, {"username": username, "password": password}, format="json", **headers)

    def test_repeated_attempts_on_one_account_are_blocked(self):
        for _ in range(10):
            self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.login().status_code, 429)
        self.assertEqual(self.login(password="test-password-123!").status_code, 429)
        self.assertEqual(self.login(username=" operator ").status_code, 429)

    def test_block_does_not_reach_other_accounts_or_other_devices(self):
        for _ in range(11):
            self.login()
        self.assertEqual(self.login(username="colega").status_code, 401)
        other = self.login(password="test-password-123!", REMOTE_ADDR="10.0.0.2")
        self.assertEqual(other.status_code, 200)

    def test_address_limit_cannot_be_dodged_by_changing_account_or_header(self):
        for number in range(60):
            result = self.login(username=f"alvo{number}", HTTP_X_FORWARDED_FOR=f"203.0.113.{number}")
            self.assertEqual(result.status_code, 401)
        self.assertEqual(self.login(username="outro", HTTP_X_FORWARDED_FOR="198.51.100.1").status_code, 429)

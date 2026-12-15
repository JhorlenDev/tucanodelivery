from django.contrib.auth import get_user_model
from django.test import TestCase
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

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

class AuthenticationTests(TestCase):
    def test_login_and_me(self):
        get_user_model().objects.create_user(username="operator", password="test-password-123!")
        client = APIClient()
        response = client.post("/api/v1/auth/token/", {"username": "operator", "password": "test-password-123!"})
        self.assertEqual(response.status_code, 200)
        client.credentials(HTTP_AUTHORIZATION="Bearer " + response.data["access"])
        self.assertEqual(client.get("/api/v1/auth/me/").data["username"], "operator")

    def test_anonymous_denied(self):
        self.assertEqual(APIClient().get("/api/v1/auth/me/").status_code, 401)

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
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

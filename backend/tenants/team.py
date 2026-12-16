"""Regras de quem pode alterar quem na equipe.

A gestão só age sobre funções abaixo da própria: o proprietário sobre gerentes e
funcionários, o gerente apenas sobre funcionários. Ninguém altera um proprietário.
"""
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from .models import Membership

Role = Membership.Role
STAFF_ROLES = frozenset({Role.ATTENDANT, Role.KITCHEN, Role.CASHIER, Role.COURIER})


class TeamPolicy:
    def __init__(self, actor):
        self.actor = actor
        self.roles = {}
        memberships = Membership.objects.filter(user=actor, active=True, branch__active=True, branch__company__active=True)
        for branch_id, role in memberships.values_list("branch_id", "role"):
            self.roles.setdefault(branch_id, set()).add(role)

    def assignable(self, branch_id):
        mine = self.roles.get(branch_id, set())
        if Role.OWNER in mine:
            return STAFF_ROLES | {Role.MANAGER}
        if Role.MANAGER in mine:
            return STAFF_ROLES
        return frozenset()

    def is_self(self, user):
        return user.pk == self.actor.pk

    def manages_access(self, user, branch_id):
        """Função e acesso valem só nesta filial."""
        if self.is_self(user):
            return False
        allowed = self.assignable(branch_id)
        return all(item.role in allowed for item in user.tenant_memberships.all() if item.branch_id == branch_id)

    def manages_account(self, user):
        """Nome e senha valem em todo lugar onde a pessoa entra.

        Sem exigir comando sobre todos os vínculos, a gestão de uma empresa
        trocaria a senha de alguém e entraria nos dados de outra.
        """
        if self.is_self(user):
            return True
        if user.is_staff or user.is_superuser:
            return False
        return all(item.role in self.assignable(item.branch_id) for item in user.tenant_memberships.all())


def end_sessions(user):
    """Invalida os tokens de renovação; o token de acesso em uso expira em minutos."""
    for token in OutstandingToken.objects.filter(user=user, expires_at__gt=timezone.now()):
        BlacklistedToken.objects.get_or_create(token=token)

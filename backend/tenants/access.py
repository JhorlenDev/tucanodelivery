from .models import Branch

def accessible_branches(user):
    if not user.is_authenticated or not user.is_active:
        return Branch.objects.none()
    return Branch.objects.filter(
        active=True, company__active=True,
        memberships__user=user, memberships__active=True,
    ).distinct()

def has_branch_role(user, branch_id, roles):
    if not user.is_authenticated or not user.is_active:
        return False
    return Branch.objects.filter(
        pk=branch_id, active=True, company__active=True,
        memberships__user=user, memberships__active=True,
        memberships__role__in=roles,
    ).exists()

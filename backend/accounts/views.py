from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.views import TokenObtainPairView
from tenants.access import accessible_branches
from tenants.models import Membership
from .throttles import LoginAccountThrottle, LoginAddressThrottle

class LoginView(TokenObtainPairView):
    throttle_classes = [LoginAddressThrottle, LoginAccountThrottle]

class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        branches = accessible_branches(request.user)
        branch_ids = list(branches.values_list("pk", flat=True))
        memberships = Membership.objects.filter(
            user=request.user, active=True, branch_id__in=branch_ids,
        ).order_by("branch_id", "role")
        return Response({
            "id": request.user.pk,
            "username": request.user.username,
            "display_name": request.user.get_full_name().strip() or request.user.get_username(),
            "branches": [str(branch_id) for branch_id in branch_ids],
            "memberships": [
                {"branch": str(membership.branch_id), "role": membership.role}
                for membership in memberships
            ],
        })

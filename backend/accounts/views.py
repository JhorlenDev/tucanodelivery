from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from tenants.access import accessible_branches

class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        branches = accessible_branches(request.user)
        return Response({"id": request.user.pk, "username": request.user.username,
                         "branches": [str(b.pk) for b in branches]})

from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from .access import accessible_branches
from .serializers import BranchSerializer

class BranchList(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BranchSerializer

    def get_queryset(self):
        return accessible_branches(self.request.user).select_related("company").order_by("name")

class BranchDetail(RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BranchSerializer

    def get_queryset(self):
        return accessible_branches(self.request.user).select_related("company")

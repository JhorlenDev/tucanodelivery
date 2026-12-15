from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import ListAPIView, RetrieveUpdateAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .access import accessible_branches, has_branch_role
from .models import Membership
from .serializers import BranchSerializer, BranchManagementSerializer, TeamMemberSerializer, TeamMemberCreateSerializer

class BranchList(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BranchSerializer

    def get_queryset(self):
        return accessible_branches(self.request.user).select_related("company").order_by("name")

class BranchDetail(RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BranchSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return accessible_branches(self.request.user).select_related("company")

    def get_serializer_class(self):
        return BranchManagementSerializer if self.request.method == "PATCH" else BranchSerializer

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        branch = self.get_object()
        if not has_branch_role(request.user, branch.pk, [Membership.Role.OWNER, Membership.Role.MANAGER]):
            raise PermissionDenied("Somente a gestão pode alterar a filial.")
        if "company_name" in request.data and not has_branch_role(request.user, branch.pk, [Membership.Role.OWNER]):
            raise PermissionDenied("Somente o proprietário pode alterar o nome da empresa.")
        return super().update(request, *args, **kwargs)

class TeamMembers(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = TeamMemberSerializer

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.branch = get_object_or_404(accessible_branches(request.user), pk=kwargs["branch_id"])
        if not has_branch_role(request.user, self.branch.pk, [Membership.Role.OWNER, Membership.Role.MANAGER]):
            raise PermissionDenied("Somente a gestão pode acessar a equipe.")

    def get_queryset(self):
        return Membership.objects.filter(branch=self.branch).select_related("user").order_by("user__username", "role")

    def create(self, request, *args, **kwargs):
        serializer = TeamMemberCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data["role"] == Membership.Role.MANAGER and not has_branch_role(request.user, self.branch.pk, [Membership.Role.OWNER]):
            raise PermissionDenied("Somente o proprietário pode cadastrar gerentes.")
        try:
            with transaction.atomic():
                user = get_user_model().objects.create_user(username=data["username"], password=data["password"], first_name=data["name"])
                member = Membership.objects.create(user=user, branch=self.branch, role=data["role"])
        except IntegrityError:
            raise ValidationError({"username": "Este usuário já está em uso."})
        return Response(TeamMemberSerializer(member).data, status=status.HTTP_201_CREATED)

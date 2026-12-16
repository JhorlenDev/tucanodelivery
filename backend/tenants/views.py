from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import ListAPIView, RetrieveUpdateAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from accounts.throttles import PasswordThrottle
from .access import accessible_branches, has_branch_role
from .models import Membership
from .serializers import BranchSerializer, BranchManagementSerializer, TeamMemberSerializer, TeamMemberCreateSerializer, TeamMemberUpdateSerializer, TeamPasswordSerializer, display_name
from .team import TeamPolicy, end_sessions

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

class TeamMixin:
    """Equipe de uma filial, restrita a proprietário e gerente."""
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.branch = get_object_or_404(accessible_branches(request.user), pk=kwargs["branch_id"])
        if not has_branch_role(request.user, self.branch.pk, [Membership.Role.OWNER, Membership.Role.MANAGER]):
            raise PermissionDenied("Somente a gestão pode acessar a equipe.")
        self.policy = TeamPolicy(request.user)

    def get_queryset(self):
        return (Membership.objects.filter(branch=self.branch).select_related("user")
                .prefetch_related("user__tenant_memberships").order_by("user__username", "role"))

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "policy": getattr(self, "policy", None)}

    def get_member(self):
        # O filtro por filial impede alcançar o vínculo de outra pelo identificador.
        return get_object_or_404(self.get_queryset(), pk=self.kwargs["pk"])

    def represent(self, member):
        return TeamMemberSerializer(member, context=self.get_serializer_context()).data

ACCOUNT_DENIED = "Você não pode alterar o nome ou a senha desta pessoa. Proprietários, e quem tem acesso a filiais que você não administra, ficam de fora."

class TeamMembers(TeamMixin, generics.ListCreateAPIView):
    serializer_class = TeamMemberSerializer

    def create(self, request, *args, **kwargs):
        serializer = TeamMemberCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data["role"] == Membership.Role.MANAGER and data["role"] not in self.policy.assignable(self.branch.pk):
            raise PermissionDenied("Somente o proprietário pode cadastrar gerentes.")
        try:
            with transaction.atomic():
                user = get_user_model().objects.create_user(username=data["username"], password=data["password"], first_name=data["name"])
                member = Membership.objects.create(user=user, branch=self.branch, role=data["role"])
        except IntegrityError:
            raise ValidationError({"username": "Este usuário já está em uso."})
        return Response(self.represent(member), status=status.HTTP_201_CREATED)

class TeamMemberDetail(TeamMixin, generics.GenericAPIView):
    serializer_class = TeamMemberUpdateSerializer

    def patch(self, request, *args, **kwargs):
        member = self.get_member()
        serializer = TeamMemberUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        role = data.get("role", member.role)
        active = data.get("active", member.active)
        name = data.get("name", display_name(member.user))
        if (role, active) != (member.role, member.active):
            if not self.policy.manages_access(member.user, self.branch.pk):
                raise PermissionDenied("Você não pode mudar a função nem o acesso desta pessoa.")
            if role != member.role and role not in self.policy.assignable(self.branch.pk):
                raise PermissionDenied("Somente o proprietário pode definir gerentes.")
        renamed = name != display_name(member.user)
        if renamed and not self.policy.manages_account(member.user):
            raise PermissionDenied(ACCOUNT_DENIED)
        try:
            with transaction.atomic():
                member.role, member.active = role, active
                member.save(update_fields=["role", "active"])
                if renamed:
                    member.user.first_name, member.user.last_name = name, ""
                    member.user.save(update_fields=["first_name", "last_name"])
        except IntegrityError:
            raise ValidationError({"role": "Esta pessoa já tem essa função nesta filial."})
        return Response(self.represent(member))

class TeamMemberPassword(TeamMixin, generics.GenericAPIView):
    serializer_class = TeamPasswordSerializer
    throttle_classes = [PasswordThrottle]

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        user = self.get_member().user
        if not self.policy.manages_account(user):
            raise PermissionDenied(ACCOUNT_DENIED)
        own = self.policy.is_self(user)
        serializer = TeamPasswordSerializer(data=request.data, context={"user": user, "own": own})
        serializer.is_valid(raise_exception=True)
        user.set_password(serializer.validated_data["password"])
        user.save(update_fields=["password"])
        end_sessions(user)
        if not own:
            return Response(status=status.HTTP_204_NO_CONTENT)
        # A própria pessoa continua conectada com um par de tokens novo.
        token = RefreshToken.for_user(user)
        return Response({"access": str(token.access_token), "refresh": str(token)})

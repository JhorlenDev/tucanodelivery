from decimal import Decimal
from django.core.exceptions import ValidationError as DjangoValidationError, PermissionDenied as DjangoPermissionDenied
from django.db import transaction, IntegrityError
from django.db.models import Exists, OuterRef, Sum
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers, status
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.response import Response
from tenants.models import Branch, Membership
from tenants.access import has_branch_role
from .models import CashTerminal, CashSession, CashMovement
from .serializers import PointUpdate
from .services import MANAGEMENT_ROLES, PAYMENT_ROLES
from .cash_services import open_cash, move_cash, close_cash, cash_expected, authorize_session, update_terminal
from .views import BranchMixin


class TerminalSerializer(serializers.ModelSerializer):
    active = serializers.BooleanField(default=True)
    in_use = serializers.SerializerMethodField()

    def get_in_use(self, terminal):
        return getattr(terminal, "in_use", False)

    class Meta:
        model = CashTerminal
        fields = ("id", "name", "active", "in_use")


class SessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CashSession
        fields = ("id", "terminal", "opened_by", "opened_at", "opening_amount", "closed_at", "closed_by", "counted_amount", "expected_amount")
        read_only_fields = fields


class MovementSerializer(serializers.ModelSerializer):
    class Meta:
        model = CashMovement
        fields = ("id", "session", "kind", "amount", "reason", "recorded_by", "created_at", "idempotency_key")
        read_only_fields = fields


class OpenInput(serializers.Serializer):
    terminal_id = serializers.UUIDField()
    opening_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal("0.00"))


class MoveInput(serializers.Serializer):
    key = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=CashMovement.Kind.choices)
    amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal("0.01"))
    reason = serializers.CharField(max_length=250)


class CloseInput(serializers.Serializer):
    counted_amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal("0.00"))


def invoke(service, **kwargs):
    try:
        return service(**kwargs)
    except DjangoValidationError as exc:
        raise ValidationError(exc.messages)
    except DjangoPermissionDenied as exc:
        raise PermissionDenied(str(exc))


class CashMixin(BranchMixin):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.require_roles(PAYMENT_ROLES)

    def sessions(self):
        qs = CashSession.objects.filter(terminal__branch=self.branch)
        if not has_branch_role(self.request.user, self.branch.pk, [Membership.Role.OWNER, Membership.Role.MANAGER]):
            qs = qs.filter(opened_by=self.request.user)
        return qs

    def session(self):
        return get_object_or_404(self.sessions(), pk=self.kwargs["pk"])

    def service(self, fn, **kwargs):
        return invoke(fn, branch=self.branch, user=self.request.user, **kwargs)


class TerminalList(CashMixin, generics.ListCreateAPIView):
    serializer_class = TerminalSerializer

    def get_queryset(self):
        open_sessions = CashSession.objects.filter(terminal=OuterRef("pk"), closed_at__isnull=True)
        return CashTerminal.objects.filter(branch=self.branch).annotate(in_use=Exists(open_sessions)).order_by("name", "pk")

    def perform_create(self, serializer):
        self.require_roles([Membership.Role.OWNER, Membership.Role.MANAGER])
        try:
            with transaction.atomic():
                serializer.save(branch=self.branch)
        except IntegrityError:
            raise ValidationError("Terminal já cadastrado.")


class TerminalDetail(CashMixin, generics.GenericAPIView):
    def patch(self, request, *args, **kwargs):
        self.require_roles(MANAGEMENT_ROLES)
        terminal = get_object_or_404(CashTerminal, branch=self.branch, pk=kwargs["pk"])
        data = PointUpdate(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        try:
            terminal = self.service(update_terminal, terminal_id=terminal.pk, **data.validated_data)
        except IntegrityError:
            raise ValidationError("Já existe um terminal com esse nome.")
        return Response(TerminalSerializer(terminal).data)


class SessionList(CashMixin, generics.ListCreateAPIView):
    serializer_class = SessionSerializer

    def get_queryset(self):
        qs = self.sessions()
        state = self.request.query_params.get("state")
        if state is not None:
            if state not in ("open", "closed"):
                raise ValidationError("Estado inválido.")
            qs = qs.filter(closed_at__isnull=state == "open")
        return qs.order_by("-opened_at", "pk")

    def create(self, request, *args, **kwargs):
        data = OpenInput(data=request.data)
        data.is_valid(raise_exception=True)
        session = self.service(open_cash, **data.validated_data)
        return Response(self.get_serializer(session).data, status=status.HTTP_201_CREATED)


class MovementList(CashMixin, generics.ListCreateAPIView):
    serializer_class = MovementSerializer

    def get_queryset(self):
        return self.session().movements.order_by("-created_at", "pk")

    def create(self, request, *args, **kwargs):
        session = self.session()
        data = MoveInput(data=request.data)
        data.is_valid(raise_exception=True)
        movement, created = self.service(move_cash, session_id=session.pk, **data.validated_data)
        return Response(self.get_serializer(movement).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class SessionClose(CashMixin, generics.GenericAPIView):
    serializer_class = SessionSerializer

    def post(self, request, *args, **kwargs):
        session = self.session()
        data = CloseInput(data=request.data)
        data.is_valid(raise_exception=True)
        closed = self.service(close_cash, session_id=session.pk, **data.validated_data)
        return Response(self.get_serializer(closed).data)


class SessionSummary(CashMixin, generics.GenericAPIView):
    @transaction.atomic
    def get(self, request, *args, **kwargs):
        Branch.objects.select_for_update().get(pk=self.branch.pk)
        session = self.session()
        expected = session.expected_amount if session.closed_at is not None else cash_expected(session)
        received = {row["method"]: format(row["total"], ".2f") for row in session.payments.values("method").annotate(total=Sum("amount"))}
        movements = {row["kind"]: format(row["total"], ".2f") for row in session.movements.values("kind").annotate(total=Sum("amount"))}
        reversed_amounts = {row["payment__method"]: format(row["total"], ".2f") for row in session.reversals.values("payment__method").annotate(total=Sum("amount"))}
        difference = None if session.counted_amount is None else format(session.counted_amount - expected, ".2f")
        return Response({"session": SessionSerializer(session).data, "expected_cash": format(expected, ".2f"), "difference": difference, "received_by_method": received, "reversed_by_method": reversed_amounts, "movements_by_kind": movements})

from decimal import Decimal
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.utils import timezone
from tenants.models import Branch, Membership
from tenants.access import has_branch_role
from .models import CashTerminal, CashSession, CashMovement, Payment
from .services import MANAGEMENT_ROLES, apply_point_changes, payment_authorize


def validate_amount(amount, positive=False):
    if not isinstance(amount, Decimal) or not amount.is_finite() or not Decimal("0") <= amount <= Decimal("9999999999999999.99") or amount != amount.quantize(Decimal("0.01")) or (positive and amount == 0):
        raise ValidationError("Valor inválido.")


def authorize_session(branch, user, session):
    payment_authorize(branch, user)
    if session.opened_by_id != user.pk and not has_branch_role(user, branch.pk, [Membership.Role.OWNER, Membership.Role.MANAGER]):
        raise PermissionDenied("Caixa de outro operador.")


def cash_expected(session):
    return session.opening_amount + sum((p.amount for p in session.payments.filter(method=Payment.Method.CASH)), Decimal("0.00")) + sum((m.amount if m.kind == CashMovement.Kind.SUPPLY else -m.amount for m in session.movements.all()), Decimal("0.00")) - sum((r.amount for r in session.reversals.filter(payment__method=Payment.Method.CASH)), Decimal("0.00"))


@transaction.atomic
def update_terminal(*, branch, user, terminal_id, name=None, active=None):
    if not has_branch_role(user, branch.pk, MANAGEMENT_ROLES):
        raise PermissionDenied("Sem permissão.")
    Branch.objects.select_for_update().get(pk=branch.pk)
    terminal = CashTerminal.objects.select_for_update().filter(branch=branch, pk=terminal_id).first()
    if terminal is None:
        raise ValidationError("Terminal indisponível.")
    # Terminal desativado recusa recebimento e estorno, então o caixa precisa fechar antes.
    if active is False and terminal.sessions.filter(closed_at__isnull=True).exists():
        raise ValidationError("Este terminal está com o caixa aberto. Feche o caixa antes de desativar.")
    return apply_point_changes(terminal, name, active)


@transaction.atomic
def open_cash(*, branch, user, terminal_id, opening_amount):
    payment_authorize(branch, user)
    validate_amount(opening_amount)
    Branch.objects.select_for_update().get(pk=branch.pk)
    terminal = CashTerminal.objects.select_for_update().filter(branch=branch, pk=terminal_id, active=True).first()
    if terminal is None:
        raise ValidationError("Terminal indisponível.")
    if terminal.sessions.filter(closed_at__isnull=True).exists():
        raise ValidationError("Terminal já aberto.")
    return CashSession.objects.create(terminal=terminal, opened_by=user, opening_amount=opening_amount)


def locked_session(branch, session_id):
    session = CashSession.objects.select_for_update().filter(terminal__branch=branch, pk=session_id).first()
    if session is None:
        raise ValidationError("Sessão indisponível.")
    return session


@transaction.atomic
def move_cash(*, branch, user, session_id, kind, amount, reason, key):
    payment_authorize(branch, user)
    validate_amount(amount, positive=True)
    if kind not in CashMovement.Kind.values or not isinstance(reason, str) or not reason.strip() or len(reason.strip()) > 250:
        raise ValidationError("Movimentação inválida.")
    reason = reason.strip()
    Branch.objects.select_for_update().get(pk=branch.pk)
    session = locked_session(branch, session_id)
    authorize_session(branch, user, session)
    existing = session.movements.filter(idempotency_key=key).first()
    if existing:
        if (existing.kind, existing.amount, existing.reason, existing.recorded_by_id) != (kind, amount, reason, user.pk):
            raise ValidationError("Chave reutilizada com dados diferentes.")
        return existing, False
    if session.closed_at is not None:
        raise ValidationError("Caixa fechado.")
    if kind == CashMovement.Kind.WITHDRAWAL and amount > cash_expected(session):
        raise ValidationError("Sangria superior ao saldo.")
    return CashMovement.objects.create(session=session, kind=kind, amount=amount, reason=reason, recorded_by=user, idempotency_key=key), True


@transaction.atomic
def close_cash(*, branch, user, session_id, counted_amount):
    payment_authorize(branch, user)
    validate_amount(counted_amount)
    Branch.objects.select_for_update().get(pk=branch.pk)
    session = locked_session(branch, session_id)
    authorize_session(branch, user, session)
    if session.closed_at is not None:
        if session.counted_amount != counted_amount:
            raise ValidationError("Caixa já fechado com outro valor.")
        return session
    session.expected_amount = cash_expected(session)
    session.counted_amount = counted_amount
    session.closed_at = timezone.now()
    session.closed_by = user
    session.save(update_fields=["expected_amount", "counted_amount", "closed_at", "closed_by"])
    return session

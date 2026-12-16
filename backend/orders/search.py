from django.db.models import Case, CharField, F, Q, Value, When
from django.db.models.functions import Cast, Concat, LPad, Trim

from .models import Order


def search_orders(queryset, term):
    """Filtra pelos mesmos dados que aparecem na tela de Pedidos."""
    term = term.replace("\x00", "").strip().lstrip("#")[:100]
    if not term:
        return queryset
    digits = Cast("number", CharField())
    queryset = queryset.annotate(
        # O número como é exibido: P001, P042, P1000.
        number_label=Case(
            When(number__lt=1000, then=Concat(Value("P"), LPad(digits, 3, Value("0")))),
            default=Concat(Value("P"), digits),
            output_field=CharField(),
        ),
        operator=Case(
            When(created_by__first_name="", created_by__last_name="", then=F("created_by__username")),
            default=Trim(Concat("created_by__first_name", Value(" "), "created_by__last_name")),
            output_field=CharField(),
        ),
        id_text=Cast("id", CharField()),
    )
    modalities = [value for value, label in Order.Modality.choices if term.lower() in label.lower()]
    return queryset.filter(
        Q(number_label__icontains=term)
        | Q(operator__icontains=term)
        | Q(tab__table__name__icontains=term)
        | Q(tab__label__icontains=term)
        | Q(modality__in=modalities)
        # Pedidos antigos sem número são identificados pelo começo do código.
        | Q(number__isnull=True, id_text__istartswith=term)
    )

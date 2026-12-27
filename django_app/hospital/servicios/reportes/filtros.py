from django.db.models import Q


Q_CONTRATADO = (
    Q(codigo__isnull=True)
    | Q(codigo__exact="")
    | Q(codigo__iexact="CONTRATADO")
)
Q_FIJO = ~Q_CONTRATADO

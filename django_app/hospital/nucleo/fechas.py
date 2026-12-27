from django.utils import timezone


def calcular_lapso(desde, hoy=None):
    if not desde:
        return 0
    hoy = hoy or timezone.localdate()
    return hoy.year - desde.year - ((hoy.month, hoy.day) < (desde.month, desde.day))

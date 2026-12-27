from datetime import timedelta
import time

from django.core.cache import cache
from django.utils import timezone

from hospital.models import RegistroSeguridad
from hospital.servicios.seguridad.constantes import ACCIONES_FUERZA_BRUTA


def _obtener_ips_bloqueadas() -> list:
    bloqueados = []
    ahora_ts = time.time()
    recientes = RegistroSeguridad.objects.filter(
        accion__in=ACCIONES_FUERZA_BRUTA,
        fecha_hora__gte=timezone.now() - timedelta(minutes=25),
    ).values_list("ip_address", "usuario_str").distinct()

    ips_vistas = set()
    usuarios_vistos = set()

    for ip, usuario_str in recientes:
        ip_limpia = (ip or "").strip()
        if ip_limpia and ip_limpia not in ips_vistas:
            ips_vistas.add(ip_limpia)
            exp_ts = cache.get(f"sec_blocked_{ip_limpia}")
            if exp_ts and exp_ts > ahora_ts:
                mins_rest = max(1, int(round((exp_ts - ahora_ts) / 60)))
                bloqueados.append({
                    "tipo": "ip",
                    "ip": ip_limpia,
                    "usuario": "",
                    "etiqueta": ip_limpia,
                    "minutos_restantes": mins_rest,
                    "expiracion_ts": exp_ts,
                })

        usr_limpio = (usuario_str or "").strip()
        usr_key = usr_limpio.lower()
        if usr_key and usr_key not in usuarios_vistos:
            usuarios_vistos.add(usr_key)
            exp_usr = cache.get(f"sec_blocked_user_{usr_key}")
            if exp_usr and exp_usr > ahora_ts:
                mins_rest = max(1, int(round((exp_usr - ahora_ts) / 60)))
                bloqueados.append({
                    "tipo": "usuario",
                    "ip": "",
                    "usuario": usr_limpio,
                    "etiqueta": f"Usuario: {usr_limpio}",
                    "minutos_restantes": mins_rest,
                    "expiracion_ts": exp_usr,
                })

    return bloqueados

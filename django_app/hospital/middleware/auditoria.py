import hashlib
import logging
import re
from urllib.parse import unquote

from django.conf import settings
from django.core.cache import cache
from django.utils.deprecation import MiddlewareMixin

from hospital.servicios.seguridad.bitacora import obtener_ip_cliente, registrar_evento_seguridad
from hospital.servicios.seguridad.bloqueos import registrar_acceso_403_anomalo
from hospital.servicios.seguridad.constantes import MOD_AMENAZA, MOD_AUTH, SEV_CRITICAL, SEV_WARNING

logger = logging.getLogger(__name__)

_PATRONES_AMENAZA = [
    (re.compile(r'(\.\./|\.\.\\)', re.IGNORECASE), "Intento de Path Traversal (../)"),
    (re.compile(r'(<script|javascript:|onerror=|<img\s+src=)', re.IGNORECASE), "Intento de Inyección XSS"),
    (re.compile(r"('|\")\s*(OR|AND)\s+('|\")?1('|\")?\s*=\s*('|\")?1", re.IGNORECASE), "Intento de SQL Injection"),
    (re.compile(r'(\bUNION\b\s+\bSELECT\b|\bSELECT\b\s+.*\bFROM\b\s+information_schema)', re.IGNORECASE), "Intento de SQL Injection Avanzado"),
    (re.compile(r'(/etc/passwd|/etc/shadow|cmd\.exe|/bin/sh)', re.IGNORECASE), "Intento de Inyección de Comandos"),
]


class SecurityAuditMiddleware(MiddlewareMixin):

    def process_request(self, request):
        ip = obtener_ip_cliente(request)
        request._client_ip = ip

        path = request.path
        rutas_estaticas = [settings.STATIC_URL, settings.MEDIA_URL, '/favicon.ico', '/get_progress/', '/respaldos/progreso/', '/backup-progress/']
        if any(path.startswith(r) for r in rutas_estaticas):
            return None

        try:
            full_path_raw = request.get_full_path()
            full_path_decoded = unquote(unquote(full_path_raw))

            for idx, (patron, desc) in enumerate(_PATRONES_AMENAZA):
                if patron.search(full_path_decoded):
                    if cache.add(f"sec_pat_log_{ip}_{idx}", True, timeout=30):
                        registrar_evento_seguridad(
                            request=request,
                            modulo=MOD_AMENAZA,
                            severidad=SEV_CRITICAL,
                            accion="PATRON_MALICIOSO_DETECTADO",
                            descripcion=f"Se detectó un patrón malicioso en la petición: {desc}",
                            detalles={
                                "ruta": path[:200],
                                "query": request.META.get('QUERY_STRING', '')[:200],
                                "patron": desc,
                            }
                        )
                    break
        except Exception:
            logger.warning("No se pudo registrar el evento en la bitácora", exc_info=True)

        return None

    def process_response(self, request, response):
        if response.status_code == 403:
            try:
                path = getattr(request, 'path', '')
                rutas_estaticas = [settings.STATIC_URL, settings.MEDIA_URL, '/favicon.ico']
                if not any(path.startswith(r) for r in rutas_estaticas):
                    ip = obtener_ip_cliente(request)
                    registrar_acceso_403_anomalo(ip, path, request=request)
                    ruta_hash = hashlib.md5(path[:200].encode("utf-8"), usedforsecurity=False).hexdigest()[:12]
                    clave_ruta = f"sec_403_log_{ip}_{ruta_hash}"
                    clave_cuota = f"sec_403_budget_{ip}"
                    if cache.add(clave_ruta, True, timeout=15):
                        usados = cache.get(clave_cuota, 0)
                        if usados < 10:
                            cache.set(clave_cuota, usados + 1, timeout=30)
                            registrar_evento_seguridad(
                                request=request,
                                modulo=MOD_AUTH,
                                severidad=SEV_WARNING,
                                accion="ACCESO_PROHIBIDO_403",
                                descripcion=f"Acceso denegado (HTTP 403) al intentar ingresar a {path[:100]}",
                                detalles={"ruta": path[:200], "status_code": 403}
                            )
            except Exception:
                logger.warning("No se pudo registrar el evento en la bitácora", exc_info=True)

        return response

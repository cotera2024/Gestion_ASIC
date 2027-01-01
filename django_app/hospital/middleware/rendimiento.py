import os
import time
from collections import deque

import psutil
from django.urls import resolve
from django.utils.deprecation import MiddlewareMixin

from hospital.middleware.catalogo_pantallas import CATALOGO_PANTALLAS
from hospital.models import RegistroSeguridad
from hospital.servicios.seguridad.bitacora import obtener_ip_cliente
from hospital.servicios.seguridad.constantes import SEV_INFO
from hospital.servicios.seguridad.poda import disparar_poda_rotativa_asincrona

process = psutil.Process(os.getpid())
_CPU_CORES = max(1, os.cpu_count() or 1)
rendimiento_cache = deque(maxlen=100)
_RAM_TTL_SEGUNDOS = 2.0
_ram_ultimo_valor = 0.0
_ram_ultimo_ts = 0.0


def _obtener_ram_muestreada() -> float:
    global _ram_ultimo_valor, _ram_ultimo_ts
    ahora = time.monotonic()
    if ahora - _ram_ultimo_ts >= _RAM_TTL_SEGUNDOS:
        try:
            _ram_ultimo_valor = round(process.memory_percent(), 2)
        except (OSError, AttributeError, RuntimeError):
            pass
        _ram_ultimo_ts = ahora
    return _ram_ultimo_valor


def _puede_registrarse(request) -> bool:
    if request.method == "POST":
        return True
    if request.method == "GET":
        ruta = request.path.lower()
        return any(p in ruta for p in ("exportar", "excel", "pdf", "descargar", "/planilla/"))
    return False

RUTAS_SIN_MEDIR = (
    '/system-stats/', '/get_progress/', '/respaldos/progreso/', '/backup-progress/',
    '/favicon.ico', '/static/', '/media/',
    '/monitor-seguridad/',
    '/submenu/', '/nube/status/',
    '/api/nominatim-proxy/', '/htmx/',
)
ACCIONES_POST = (
    (("eliminar", "borrar"), "ELIMINACION_REGISTRO"),
    (("exportar", "excel", "pdf"), "EXPORTACION_DATOS"),
    (("editar", "modificar"), "MODIFICACION_DATOS"),
    (("crear", "registrar", "nuevo", "nueva"), "REGISTRO_DATOS"),
    (("jubilar", "egresar", "suspender", "reposar", "incapacitar", "reincorporar", "fallecer"), "CAMBIO_ESTATUS_PERSONAL"),
    (("sueldo",), "AJUSTE_SUELDOS"),
    (("correo", "gmail"), "ENVIO_CORREO"),
    (("reaccionar",), "INTERACCION_NOTICIA"),
    (("desbloquear",), "IP_DESBLOQUEADA_MANUAL"),
)


def _inferir_modulo_seccion(path: str, url_name: str = "") -> str:
    p = (path + " " + (url_name or "")).lower()
    if any(k in p for k in ["monitor-seguridad", "monitor_seguridad", "limpiar-registros"]):
        return "sistema"
    if any(k in p for k in ["trabajad", "nomina", "reposo", "jubila", "egresa", "falleci", "incapacita", "sueldo", "personal"]):
        return "personal"
    if any(k in p for k in ["expediente", "biblioteca", "documento", "carpeta", "archivo"]):
        return "expedientes"
    if any(k in p for k in ["backup", "respaldo", "bunker", "restaurar", "drive"]):
        return "bunker"
    if any(k in p for k in ["supervisor", "usuario", "login", "password", "auth", "perfil", "cuenta"]):
        return "auth"
    if any(k in p for k in ["bloqueo", "amenaza", "403", "ataque"]):
        return "amenaza"
    return "sistema"


def _obtener_info_plantilla(path: str, method: str = "GET", match=None):
    try:
        match = match or resolve(path)
        url_name = match.url_name
        if not url_name:
            partes = [p for p in path.strip("/").split("/") if p]
            alias = " ".join(partes).replace("_", " ").replace("-", " ").title() if partes else "Portal Principal"
            desc = f"Operación y procesamiento de datos en {alias}." if method == "POST" else f"Navegación y consulta en sección {alias}."
            return {"alias": alias, "descripcion": desc}, match

        info = CATALOGO_PANTALLAS.get(url_name)
        if not info:
            alias = url_name.replace("_", " ").replace("-", " ").title()
            desc = f"Acción procesada en {alias}." if method == "POST" else f"Consulta de {alias}."
            info = {"alias": alias, "descripcion": desc}
        else:
            alias = info["alias"]
            base_desc = info["descripcion"]
            if method == "POST":
                al = alias.lower()
                ul = url_name.lower()
                if any(w in ul or w in al for w in ["eliminar", "borrar"]):
                    desc = f"Confirmación de borrado o eliminación en {alias}."
                elif any(w in ul or w in al for w in ["editar", "modificar"]):
                    desc = f"Actualización y guardado de cambios en {alias}."
                elif any(w in ul or w in al for w in ["crear", "nuevo", "nueva", "alta", "registrar", "registro"]):
                    desc = f"Registro y guardado de nueva información en {alias}."
                elif any(w in ul or w in al for w in ["jubilar", "egresar", "suspender", "reposar", "incapacitar", "reincorporar", "fallecer"]):
                    desc = f"Aplicación y registro de cambio de estatus de personal: {alias}."
                elif any(w in ul or w in al for w in ["exportar", "informe", "descargar"]):
                    desc = f"Generación y descarga de archivo/reporte en {alias}."
                elif any(w in ul or w in al for w in ["sueldo", "salario"]):
                    desc = "Ejecución y aplicación de ajuste salarial masivo en el sistema."
                elif any(w in ul or w in al for w in ["correo", "redactar", "mensaje", "gmail"]):
                    desc = "Envío y procesamiento de mensaje o comunicación institucional."
                elif any(w in ul or w in al for w in ["desbloquear"]):
                    desc = "Levantamiento administrativo de bloqueo de seguridad para equipo."
                elif any(w in ul or w in al for w in ["reaccionar", "like"]):
                    desc = "Registro de interacción o reacción en publicación."
                else:
                    desc = f"Guardado y procesamiento de datos en {alias}."
                info = {"alias": alias, "descripcion": desc}
            else:
                info = {"alias": alias, "descripcion": base_desc}

        return info, match
    except Exception:
        partes = [p for p in path.strip("/").split("/") if p]
        if partes:
            alias = " ".join(partes).replace("_", " ").replace("-", " ").title()
            desc = f"Acción procesada en {alias}." if method == "POST" else f"Acceso a {alias}."
            return {"alias": alias, "descripcion": desc}, None
        return None, None


RUTAS_SIN_REGISTRO_GENERICO = {
    "registrar_trabajador", "editar_trabajador", "crear_supervisor", "panel_supervisores",
    "eliminar_supervisor", "toggle_supervisor", "restablecer_clave_supervisor",
    "adminlogin", "logout", "cambiar_contraseña",
    "ia_preguntas", "ia_preguntas_alias", "reaccionar_noticia", "detalles_reaccion",
    "detectar_modelos_ia", "edit_client_settings", "enviar_correo",
    "limpiar_registros_seguridad_ajax", "desbloquear_ip_ajax", "exportar_auditoria_excel",
    "backup_restore", "backup_en_nube", "borrar_backup_drive", "restaurar_backup_drive",
    "ejecutar_respaldo_ahora", "eliminar_respaldo_auto", "restaurar_respaldo_auto",
}


def _evento_importante(request, response, url_name):
    if url_name in RUTAS_SIN_REGISTRO_GENERICO:
        return False
    if request.method != "POST":
        return True
    return 300 <= response.status_code < 400 or "json" in response.get("Content-Type", "")
def _accion_de_bitacora(metodo, nombre_ruta):
    if metodo == "POST":
        for palabras, accion in ACCIONES_POST:
            if any(p in nombre_ruta for p in palabras):
                return accion
        return "OPERACION_SISTEMA"
    if any(p in nombre_ruta for p in ("exportar", "excel", "pdf")):
        return "EXPORTACION_DATOS"
    return None


def _registrar_movimiento(request, response, info, url_name, medidas):
    nombre_ruta = (url_name or "").lower()
    accion = _accion_de_bitacora(request.method, nombre_ruta)
    if accion is None or not _evento_importante(request, response, nombre_ruta):
        return
    RegistroSeguridad.objects.create(
        usuario=request.user,
        usuario_str=request.user.username,
        ip_address=obtener_ip_cliente(request),
        user_agent=request.META.get('HTTP_USER_AGENT', '')[:255],
        modulo=_inferir_modulo_seccion(request.path, url_name),
        severidad=SEV_INFO,
        accion=accion,
        descripcion=info["descripcion"],
        detalles={
            "funcion": info["alias"],
            "descripcion": info["descripcion"],
            "ruta": request.path,
            "metodo": request.method,
            **medidas,
        }
    )
    disparar_poda_rotativa_asincrona()


class MonitorRendimientoMiddleware(MiddlewareMixin):
    def process_request(self, request):
        if request.path.startswith(RUTAS_SIN_MEDIR) or 'progress' in request.path:
            return None
        if not _puede_registrarse(request):
            return None
        request._start_time = time.perf_counter()
        try:
            ct = process.cpu_times()
            request._cpu_times_inicio = ct.user + ct.system
        except (OSError, AttributeError, RuntimeError):
            request._cpu_times_inicio = None
        return None

    def process_response(self, request, response):
        if request.path.startswith(RUTAS_SIN_MEDIR) or 'progress' in request.path or not hasattr(request, '_start_time'):
            return response

        debe_registrar = (
            hasattr(request, 'user')
            and request.user.is_authenticated
            and 200 <= response.status_code < 400
            and request.method in ('GET', 'POST')
        )
        if not debe_registrar:
            return response

        match = getattr(request, "resolver_match", None)
        url_name = getattr(match, "url_name", "") if match else ""
        nombre_ruta = (url_name or "").lower()
        accion = _accion_de_bitacora(request.method, nombre_ruta)
        if accion is None or not _evento_importante(request, response, nombre_ruta):
            return response

        info, match = _obtener_info_plantilla(request.path, request.method, match)
        if not info:
            return response

        elapsed_s = max(time.perf_counter() - request._start_time, 1e-6)
        cpu_pct = 0.0
        try:
            if getattr(request, "_cpu_times_inicio", None) is not None:
                ct_fin = process.cpu_times()
                cpu_delta = max(0.0, (ct_fin.user + ct_fin.system) - request._cpu_times_inicio)
                cpu_pct = min(100.0, round((cpu_delta / (elapsed_s * _CPU_CORES)) * 100.0, 2))
        except (OSError, AttributeError, RuntimeError, ZeroDivisionError):
            cpu_pct = 0.0

        medidas = {
            "tiempo_ms": round(elapsed_s * 1000, 2),
            "cpu": cpu_pct,
            "ram": _obtener_ram_muestreada(),
        }
        rendimiento_cache.append({"ruta": request.path, "alias": info["alias"], "descripcion": info["descripcion"], **medidas})

        try:
            _registrar_movimiento(request, response, info, url_name, medidas)
        except Exception:
            pass
        return response

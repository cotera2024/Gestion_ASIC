import logging
import hashlib

from django.core.cache import cache
from django.db.models import Q
from django.template.response import TemplateResponse as render

from hospital.forms.constancias import BuscarConstanciaPublicaForm
from hospital.models import Trabajador
from hospital.nucleo.cifrado import obtener_hashes_compatibilidad
from hospital.servicios.configuracion import obtener_config_o_error

logger = logging.getLogger(__name__)


MAX_FALLOS_POR_CEDULA = 5
MAX_FALLOS_POR_IP = 20
VENTANA_FALLOS_SEGUNDOS = 15 * 60


def _claves_fallos_publicos(cedula, request):
    ip = request.META.get("REMOTE_ADDR", "")
    ced = hashlib.sha256(str(cedula).encode()).hexdigest()
    return f"constancia_fallos_ced_{ced}", f"constancia_fallos_ip_{ip}"


def _sumar_fallo(clave):
    if cache.add(clave, 1, VENTANA_FALLOS_SEGUNDOS):
        return 1
    try:
        return cache.incr(clave)
    except ValueError:
        cache.set(clave, 1, VENTANA_FALLOS_SEGUNDOS)
        return 1


def _buscar_trabajador_publico_seguro(form, request):
    if not form.is_valid():
        return None, False
    cedula = form.cleaned_data.get("cedula")

    clave_ced, clave_ip = _claves_fallos_publicos(cedula, request)
    if cache.get(clave_ced, 0) >= MAX_FALLOS_POR_CEDULA or cache.get(clave_ip, 0) >= MAX_FALLOS_POR_IP:
        request.bloqueo_constancia = True
        return None, True

    hashes_ced = obtener_hashes_compatibilidad(cedula)
    trabajador = (
        Trabajador.objects.select_related("cargo")
        .filter(Q(_cedula_hash__in=hashes_ced), estatus__in=("activo", "reposo"))
        .first()
    )
    fecha_nac_param = (request.GET.get("fecha_nacimiento") or "").strip()
    if trabajador and fecha_nac_param:
        fecha_real = trabajador.fecha_nacimiento.strftime("%Y-%m-%d") if trabajador.fecha_nacimiento else ""
        if fecha_real != fecha_nac_param:
            trabajador = None
    if trabajador:
        cache.delete(clave_ced)
        if hasattr(request, "session"):
            request.session["publico_autorizado_trabajador_id"] = trabajador.id
        return trabajador, True

    fallos_ced = _sumar_fallo(clave_ced)
    fallos_ip = _sumar_fallo(clave_ip)
    if fallos_ced == MAX_FALLOS_POR_CEDULA or fallos_ip == MAX_FALLOS_POR_IP:
        try:
            from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
            from hospital.servicios.seguridad.constantes import MOD_AMENAZA, SEV_WARNING
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_AMENAZA,
                severidad=SEV_WARNING,
                accion="BLOQUEO_CONSTANCIA_PUBLICA",
                descripcion="Portal público de constancias bloqueado temporalmente por exceso de intentos fallidos.",
                detalles={"fallos_cedula": fallos_ced, "fallos_ip": fallos_ip},
            )
        except Exception as e_log:
            logger.error("Error registrando bloqueo de constancias: %s", e_log)
    return None, True


def _consulta_publica(request, plantilla):
    config, error = obtener_config_o_error(request)
    if error:
        return error
    form = BuscarConstanciaPublicaForm(request.GET or None)
    trabajador, busqueda_realizada = _buscar_trabajador_publico_seguro(form, request)

    return render(
        request,
        plantilla,
        {
            "form": form,
            "trabajador": trabajador,
            "trabajadores": [trabajador] if trabajador else [],
            "busqueda_realizada": busqueda_realizada,
            "bloqueo_intentos": getattr(request, "bloqueo_constancia", False),
            "config": config,
        },
    )


def planilla_trabajador_aceptacion(request):
    return _consulta_publica(request, "pc/publico/constancia_aceptacion.html")


def planilla_trabajador_trabajo(request):
    return _consulta_publica(request, "pc/publico/constancia_trabajo.html")


def planilla_ubicacion_publico(request):
    return _consulta_publica(request, "pc/publico/constancia_ubicacion.html")

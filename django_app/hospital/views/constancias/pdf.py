from datetime import date
import logging

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.loader import get_template

from hospital.models import Trabajador
from hospital.nucleo.pdf_concurrencia import generar_pdf_controlado
from hospital.servicios.configuracion import obtener_config_o_error
from hospital.servicios.constancias.pdf_reportlab import generar_constancia_reportlab
from hospital.views.constancias.busqueda import _resolver_sueldo_cargo
from hospital.views.expedientes.exportacion import _convertir_archivo_a_base64

logger = logging.getLogger(__name__)


def _verificar_autorizacion_descarga_pdf(request, trabajador_id: int) -> bool:
    if request.user and request.user.is_authenticated:
        if request.user.is_superuser or request.user.groups.filter(name__in=["ADMIN", "Supervisor"]).exists():
            return True
    if hasattr(request, "session") and request.session.get("publico_autorizado_trabajador_id") == trabajador_id:
        return True
    return False


def _constancia_pdf(request, trabajador_id, pantalla_publica, plantilla, prefijo_archivo, mensaje_error, tipo_reportlab):
    if not _verificar_autorizacion_descarga_pdf(request, trabajador_id):
        messages.error(request, "Acceso denegado: Debe validar su cédula y fecha de nacimiento para descargar su constancia.")
        return redirect(pantalla_publica)

    config, error = obtener_config_o_error(request)
    if error:
        return error
    trabajador = get_object_or_404(
        Trabajador.objects.select_related("cargo"), id=trabajador_id
    )
    if not trabajador.cargo:
        from hospital.models import Cargo
        trabajador.cargo = Cargo(nombre="No especificado", sueldo=None)
    sueldo_cargo = _resolver_sueldo_cargo({"cargo_sueldo": trabajador.cargo.sueldo})
    fecha_actual = date.today()

    try:
        pdf_bytes = generar_constancia_reportlab(
            tipo=tipo_reportlab,
            trabajador=trabajador,
            config=config,
            fecha_actual=fecha_actual,
            sueldo_cargo=sueldo_cargo,
        )
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="{prefijo_archivo}_{trabajador.cedula}.pdf"'
        )
        return response
    except Exception:
        logger.warning("Fallo al generar constancia '%s' con ReportLab; usando fallback HTML->PDF.", tipo_reportlab, exc_info=True)

    logo_izq_b64 = _convertir_archivo_a_base64(config.logo_izq) if config and config.logo_izq else ""
    logo_centro_b64 = _convertir_archivo_a_base64(config.logo_centro) if config and config.logo_centro else ""
    logo_der_b64 = _convertir_archivo_a_base64(config.logo_der) if config and config.logo_der else ""
    context = {
        "trabajador": trabajador,
        "fecha_actual": fecha_actual,
        "config": config,
        "sueldo_cargo": sueldo_cargo,
        "logo_izq_b64": logo_izq_b64,
        "logo_centro_b64": logo_centro_b64,
        "logo_der_b64": logo_der_b64,
    }
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="{prefijo_archivo}_{trabajador.cedula}.pdf"'
    )
    template = get_template(plantilla)
    html = template.render(context)
    pisa_status = generar_pdf_controlado(html, dest=response)
    if pisa_status.err:
        return HttpResponse(mensaje_error, status=500)
    return response


def generar_planilla_pdf(request, trabajador_id):
    return _constancia_pdf(
        request, trabajador_id, "publico_trabajo",
        "pc/constancias/constancia_trabajo.html", "Planilla",
        "Error al generar la planilla", tipo_reportlab="trabajo",
    )


def generar_constancia_aceptacion(request, trabajador_id):
    return _constancia_pdf(
        request, trabajador_id, "publico_aceptacion",
        "pc/constancias/constancia_aceptacion.html", "Constancia",
        "Error al generar la constancia", tipo_reportlab="aceptacion",
    )


def generar_constancia_articulo(request, trabajador_id):
    return _constancia_pdf(
        request, trabajador_id, "publico_ubicacion",
        "pc/constancias/constancia_ubicacion.html", "constancia_articulo",
        "Hubo un error al generar el PDF", tipo_reportlab="ubicacion",
    )

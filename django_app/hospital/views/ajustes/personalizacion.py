import logging
from functools import wraps

from django.contrib import messages
from django.db import DatabaseError
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse as render
from django.views.decorators.http import require_POST

from hospital.forms.ajustes import ImagenDeFondoForm, PreferenciasUsuarioForm
from hospital.models import ConfiguracionPlantel, PreferenciasUsuario
from hospital.nucleo.grupos import nombres_de_grupos

logger = logging.getLogger(__name__)

MENSAJE_SIN_TABLA = "La personalización aún no está disponible: falta actualizar la base de datos del sistema."


def _preferencias_de(usuario):
    return PreferenciasUsuario.objects.get_or_create(user=usuario)[0]


def _con_tabla_disponible(vista):
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        try:
            return vista(request, *args, **kwargs)
        except DatabaseError:
            logger.exception("No se pudo leer la apariencia del usuario")
            messages.error(request, MENSAJE_SIN_TABLA)
            return redirect("admin-dashboard")
    return envoltura


def _primer_error(form):
    return next(iter(form.errors.values()))[0]


def _es_admin(usuario):
    return usuario.is_superuser or "ADMIN" in nombres_de_grupos(usuario)


@_con_tabla_disponible
def personalizacion(request):
    preferencias = _preferencias_de(request.user)
    es_admin = _es_admin(request.user)
    pantallas_inicio = [
        (clave, nombre)
        for clave, nombre in PreferenciasUsuario.PANTALLAS_INICIO
        if es_admin or clave not in PreferenciasUsuario.PANTALLAS_SOLO_ADMIN
    ]
    return render(request, "pc/ajustes/personalizacion.html", {
        "pantalla_personalizacion": True,
        "preferencias": preferencias,
        "modos": PreferenciasUsuario.MODOS,
        "paletas": PreferenciasUsuario.PALETAS,
        "distribuciones": PreferenciasUsuario.DISTRIBUCIONES,
        "distribuciones_movil": PreferenciasUsuario.DISTRIBUCIONES_MOVIL,
        "esquinas_opciones": PreferenciasUsuario.ESQUINAS,
        "escalas_texto": PreferenciasUsuario.ESCALAS_TEXTO,
        "pantallas_inicio": pantallas_inicio,
        "es_admin_de_portada": es_admin,
        "plantel": ConfiguracionPlantel.objects.first(),
    })


@require_POST
def guardar_preferencias(request):
    try:
        form = PreferenciasUsuarioForm(
            request.POST,
            instance=_preferencias_de(request.user),
            es_admin=_es_admin(request.user),
        )
        if not form.is_valid():
            return JsonResponse({"ok": False, "mensaje": _primer_error(form)}, status=400)
        form.save()
    except DatabaseError:
        logger.exception("No se pudo guardar la apariencia del usuario")
        return JsonResponse({"ok": False, "mensaje": MENSAJE_SIN_TABLA}, status=503)
    return JsonResponse({"ok": True})


@require_POST
@_con_tabla_disponible
def restablecer_preferencias(request):
    preferencias = _preferencias_de(request.user)
    preferencias.modo = "claro"
    preferencias.paleta = "clasico"
    preferencias.distribucion = "clasica"
    preferencias.distribucion_movil = "clasica"
    preferencias.esquinas = "estandar"
    preferencias.escala_texto = "normal"
    preferencias.alto_contraste = False
    preferencias.pantalla_inicio = "admin-dashboard"
    preferencias.sonido = True
    preferencias.reducir_animaciones = False
    preferencias.fondo = None
    preferencias.fondo_movil = None
    preferencias.save()
    messages.success(request, "Tu personalización se ha restablecido a los valores de fábrica.")
    return redirect("personalizacion")


def _aplicar_imagen(request, instancia, campo):
    form = ImagenDeFondoForm(request.POST, request.FILES, es_movil=(campo == "fondo_movil"))
    if not form.is_valid():
        messages.error(request, _primer_error(form))
        return False
    valor = None if form.cleaned_data["restaurar"] else form.cleaned_data["imagen"]
    setattr(instancia, campo, valor)
    instancia.save()
    return True


@require_POST
@_con_tabla_disponible
def cambiar_fondo(request, dispositivo):
    campo = {"pc": "fondo", "movil": "fondo_movil"}.get(dispositivo)
    if not campo:
        return HttpResponseBadRequest("Dispositivo no válido.")
    if _aplicar_imagen(request, _preferencias_de(request.user), campo):
        messages.success(request, "Fondo del panel actualizado.")
    return redirect("personalizacion")


@require_POST
def cambiar_portada(request):
    plantel = ConfiguracionPlantel.objects.first() or ConfiguracionPlantel()
    if plantel.pk is None and request.POST.get("restaurar"):
        messages.success(request, "La portada ya usa la imagen predeterminada.")
    elif _aplicar_imagen(request, plantel, "foto_plantel"):
        messages.success(request, "Imagen de la portada pública actualizada.")
    return redirect("personalizacion")

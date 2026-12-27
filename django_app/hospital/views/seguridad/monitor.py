from datetime import timedelta
import logging

from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.template.response import TemplateResponse as render
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from hospital.decorators import es_admin
from hospital.models import RegistroSeguridad
from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
from hospital.servicios.seguridad.constantes import (
    ACCIONES_FUERZA_BRUTA,
    MOD_AMENAZA,
    MOD_AUTH,
    MOD_BUNKER,
    MOD_EXPEDIENTES,
    MOD_PERSONAL,
    MOD_SISTEMA,
    SEV_CRITICAL,
    SEV_INFO,
    SEV_WARNING,
)
from hospital.servicios.seguridad.consultas import _obtener_ips_bloqueadas

logger = logging.getLogger(__name__)


@login_required
def monitor_seguridad(request):
    ahora = timezone.now()
    hoy_inicio = timezone.localtime(ahora).replace(hour=0, minute=0, second=0, microsecond=0)
    hace_7_dias = ahora - timedelta(days=7)
    hace_24_horas = ahora - timedelta(hours=24)

    filtro_incidentes = Q(severidad__in=[SEV_WARNING, SEV_CRITICAL]) | Q(modulo=MOD_AMENAZA)
    metricas = RegistroSeguridad.objects.aggregate(
        criticos_hoy=Count("id", filter=Q(severidad=SEV_CRITICAL, fecha_hora__gte=hoy_inicio)),
        fuerza_bruta_semana=Count("id", filter=Q(accion__in=ACCIONES_FUERZA_BRUTA, fecha_hora__gte=hace_7_dias)),
        advertencias_semana=Count("id", filter=Q(severidad=SEV_WARNING, fecha_hora__gte=hace_7_dias)),
        total_incidentes=Count("id", filter=filtro_incidentes),
        total_movimientos=Count("id"),
    )
    criticos_hoy = metricas["criticos_hoy"]
    fuerza_bruta_semana = metricas["fuerza_bruta_semana"]
    advertencias_semana = metricas["advertencias_semana"]
    total_incidentes = metricas["total_incidentes"]
    total_movimientos = metricas["total_movimientos"]

    dispositivos_activos_24h = (
        RegistroSeguridad.objects.filter(fecha_hora__gte=hace_24_horas)
        .values_list("ip_address", flat=True)
        .distinct()
        .count()
    )

    ips_bloqueadas = _obtener_ips_bloqueadas()

    tab_activo = request.GET.get("tab", "movimientos").strip().lower()
    if tab_activo not in ["movimientos", "incidentes"]:
        tab_activo = "movimientos"

    filtro_sev = request.GET.get("severidad", "").strip()
    filtro_mod = request.GET.get("modulo", "").strip()
    filtro_rango = request.GET.get("rango", "7d").strip()
    busqueda = request.GET.get("q", "").strip()

    qs = RegistroSeguridad.objects.select_related("usuario").prefetch_related("usuario__groups")

    if tab_activo == "incidentes":
        qs = qs.filter(filtro_incidentes)

    if filtro_sev in [SEV_CRITICAL, SEV_WARNING, SEV_INFO]:
        qs = qs.filter(severidad=filtro_sev)

    if filtro_mod in [MOD_AUTH, MOD_PERSONAL, MOD_EXPEDIENTES, MOD_BUNKER, MOD_SISTEMA, MOD_AMENAZA]:
        qs = qs.filter(modulo=filtro_mod)

    if filtro_rango == "hoy":
        qs = qs.filter(fecha_hora__gte=hoy_inicio)
    elif filtro_rango == "7d":
        qs = qs.filter(fecha_hora__gte=hace_7_dias)
    elif filtro_rango == "30d":
        qs = qs.filter(fecha_hora__gte=ahora - timedelta(days=30))

    if busqueda:
        qs = qs.filter(
            Q(ip_address__icontains=busqueda)
            | Q(usuario_str__icontains=busqueda)
            | Q(descripcion__icontains=busqueda)
            | Q(accion__icontains=busqueda)
        )

    paginator = Paginator(qs, 25)
    page_number = request.GET.get("page", 1)
    page_obj = paginator.get_page(page_number)

    context = {
        "page_obj": page_obj,
        "criticos_hoy": criticos_hoy,
        "fuerza_bruta_semana": fuerza_bruta_semana,
        "advertencias_semana": advertencias_semana,
        "dispositivos_activos_24h": dispositivos_activos_24h,
        "ips_bloqueadas": ips_bloqueadas,
        "tab_activo": tab_activo,
        "total_movimientos": total_movimientos,
        "total_incidentes": total_incidentes,
        "filtro_sev": filtro_sev,
        "filtro_mod": filtro_mod,
        "filtro_rango": filtro_rango,
        "busqueda": busqueda,
        "total_registros": paginator.count,
    }

    return render(request, "pc/seguridad/monitor_seguridad.html", context)


@login_required
@csrf_protect
@require_POST
def limpiar_registros_seguridad_ajax(request):
    if not es_admin(request.user):
        return JsonResponse({"status": "error", "message": "Permiso denegado. Solo administradores pueden limpiar la bitácora."}, status=403)

    modo = request.POST.get("modo", "no_criticos").strip()

    try:
        if modo == "todos":
            eliminados, _ = RegistroSeguridad.objects.all().delete()
            mensaje = f"Se ha vaciado todo el historial de la bitácora ({eliminados} registros eliminados)."
        else:
            eliminados, _ = RegistroSeguridad.objects.filter(severidad__in=[SEV_INFO, SEV_WARNING]).delete()
            mensaje = f"Se eliminaron {eliminados} registros de movimientos rutinarios. Los incidentes críticos de seguridad se mantienen preservados."

        registrar_evento_seguridad(
            request=request,
            modulo=MOD_SISTEMA,
            severidad=SEV_WARNING if modo == "todos" else SEV_INFO,
            accion="BITACORA_VACIADA",
            descripcion=f"El administrador '{request.user.username}' ejecutó la limpieza de la bitácora (Modo: {modo}, {eliminados} registros eliminados).",
            usuario=request.user,
            detalles={"modo": modo, "eliminados": eliminados}
        )

        return JsonResponse({"status": "ok", "message": mensaje, "eliminados": eliminados})
    except Exception:
        logger.exception("Error al limpiar bitácora de seguridad")
        return JsonResponse({"status": "error", "message": "No se pudo limpiar la bitácora. Intente nuevamente."}, status=500)


@login_required
@csrf_protect
@require_POST
def desbloquear_ip_ajax(request):
    if not es_admin(request.user):
        return JsonResponse({"status": "error", "message": "Permiso denegado."}, status=403)

    ip_a_desbloquear = request.POST.get("ip", "").strip()
    usuario_a_desbloquear = request.POST.get("usuario", "").strip()
    if not ip_a_desbloquear and not usuario_a_desbloquear:
        return JsonResponse({"status": "error", "message": "Debe indicar un equipo/IP o usuario válido."}, status=400)

    if ip_a_desbloquear:
        cache.delete(f"sec_blocked_{ip_a_desbloquear}")
        cache.delete(f"sec_fails_{ip_a_desbloquear}")
        cache.delete(f"sec_fails_llave_{ip_a_desbloquear}")
        cache.delete(f"sec_identificar_preguntas_{ip_a_desbloquear}")

    if usuario_a_desbloquear:
        u_low = usuario_a_desbloquear.lower()
        cache.delete(f"sec_blocked_user_{u_low}")
        cache.delete(f"sec_fails_user_{u_low}")
        cache.delete(f"sec_notified_sup_{u_low}")
        if ip_a_desbloquear:
            cache.delete(f"sec_fails_user_ip_{u_low}_{ip_a_desbloquear}")
            cache.delete(f"sec_notified_admin_{ip_a_desbloquear}_{u_low}")

    objetivo = (
        f"el equipo/IP {ip_a_desbloquear}" if ip_a_desbloquear and not usuario_a_desbloquear
        else f"la cuenta '{usuario_a_desbloquear}'" if usuario_a_desbloquear and not ip_a_desbloquear
        else f"la cuenta '{usuario_a_desbloquear}' y el equipo/IP {ip_a_desbloquear}"
    )

    registrar_evento_seguridad(
        request=request,
        modulo=MOD_AUTH,
        severidad=SEV_INFO,
        accion="IP_DESBLOQUEADA_MANUAL",
        descripcion=f"El administrador '{request.user.username}' levantó manualmente el bloqueo de seguridad para {objetivo}.",
        usuario=request.user,
        detalles={"ip_desbloqueada": ip_a_desbloquear, "usuario_desbloqueado": usuario_a_desbloquear}
    )

    return JsonResponse({
        "status": "ok",
        "message": f"Se ha desbloqueado exitosamente {objetivo}."
    })

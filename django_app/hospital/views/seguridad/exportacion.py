from datetime import timedelta
from io import BytesIO
import logging

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone

from hospital.models import ConfiguracionPlantel, RegistroSeguridad
from hospital.servicios.seguridad.constantes import MOD_AMENAZA, MOD_AUTH, MOD_BUNKER, MOD_EXPEDIENTES, MOD_PERSONAL, MOD_SISTEMA, SEV_CRITICAL, SEV_INFO, SEV_WARNING

logger = logging.getLogger(__name__)
LIMITE_FILAS_AUDITORIA = 2500


def _sanitizar_celda_excel(valor):
    if valor is None:
        return ""
    texto = str(valor)
    if texto and texto[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + texto
    return texto


@login_required
def exportar_auditoria_excel(request):
    import xlsxwriter

    tab = request.GET.get("tab", "movimientos").strip()
    filtro_sev = request.GET.get("severidad", "").strip()
    filtro_mod = request.GET.get("modulo", "").strip()
    filtro_rango = request.GET.get("rango", "7d").strip()
    busqueda = request.GET.get("q", "").strip()

    ahora = timezone.now()
    ahora_local = timezone.localtime(ahora)
    qs = RegistroSeguridad.objects.select_related("usuario").prefetch_related("usuario__groups")

    if tab == "incidentes":
        qs = qs.filter(Q(severidad__in=[SEV_WARNING, SEV_CRITICAL]) | Q(modulo=MOD_AMENAZA))

    if filtro_sev in [SEV_CRITICAL, SEV_WARNING, SEV_INFO]:
        qs = qs.filter(severidad=filtro_sev)
    if filtro_mod in [MOD_AUTH, MOD_PERSONAL, MOD_EXPEDIENTES, MOD_BUNKER, MOD_SISTEMA, MOD_AMENAZA]:
        qs = qs.filter(modulo=filtro_mod)
    if filtro_rango == "hoy":
        qs = qs.filter(fecha_hora__gte=ahora_local.replace(hour=0, minute=0, second=0, microsecond=0))
    elif filtro_rango == "7d":
        qs = qs.filter(fecha_hora__gte=ahora - timedelta(days=7))
    elif filtro_rango == "30d":
        qs = qs.filter(fecha_hora__gte=ahora - timedelta(days=30))

    if busqueda:
        qs = qs.filter(
            Q(ip_address__icontains=busqueda)
            | Q(usuario_str__icontains=busqueda)
            | Q(descripcion__icontains=busqueda)
            | Q(accion__icontains=busqueda)
        )

    plantel = ConfiguracionPlantel.objects.order_by("-id").first()
    output = BytesIO()
    wb = xlsxwriter.Workbook(output, {"in_memory": True, "remove_timezone": True})
    ws = wb.add_worksheet("Auditoría de Actividades")

    fmt_titulo = wb.add_format({"font_name": "Arial", "font_size": 14, "bold": True, "font_color": "#FFFFFF", "bg_color": "#1E293B", "align": "center", "valign": "vcenter"})
    fmt_sub = wb.add_format({"font_name": "Arial", "font_size": 9, "italic": True, "font_color": "#475569", "align": "center", "valign": "vcenter"})
    fmt_header = wb.add_format({"font_name": "Arial", "font_size": 10, "bold": True, "font_color": "#FFFFFF", "bg_color": "#334155", "align": "center", "valign": "vcenter", "border": 1, "border_color": "#CBD5E1"})
    fmt_celda = wb.add_format({"font_name": "Arial", "font_size": 9, "border": 1, "border_color": "#CBD5E1"})
    fmt_crit = wb.add_format({"font_name": "Arial", "font_size": 9, "bold": True, "font_color": "#991B1B", "bg_color": "#FEE2E2", "align": "center", "border": 1, "border_color": "#CBD5E1"})
    fmt_warn = wb.add_format({"font_name": "Arial", "font_size": 9, "bold": True, "font_color": "#92400E", "bg_color": "#FEF3C7", "align": "center", "border": 1, "border_color": "#CBD5E1"})
    fmt_info = wb.add_format({"font_name": "Arial", "font_size": 9, "font_color": "#0369A1", "bg_color": "#E0F2FE", "align": "center", "border": 1, "border_color": "#CBD5E1"})

    ws.merge_range("A1:L1", f"BITÁCORA DE AUDITORÍA Y TELEMETRÍA - {plantel.nombre_plantel if plantel else 'ASIC'}", fmt_titulo)
    ws.set_row(0, 35)

    total_qs = qs.count()
    filas_exportar = list(qs[:LIMITE_FILAS_AUDITORIA])
    etiqueta_total = (
        f"Mostrando {len(filas_exportar)} de {total_qs} registros (límite máximo por exportación)"
        if total_qs > LIMITE_FILAS_AUDITORIA
        else f"Total registros: {total_qs}"
    )

    ws.merge_range("A2:L2", f"Generado el: {ahora_local.strftime('%d/%m/%Y %I:%M %p')} | Usuario emisor: {request.user.username} | {etiqueta_total}", fmt_sub)

    columnas = ["ID", "Fecha y Hora", "Nivel", "Sección", "Actividad / Función", "Usuario", "Rol", "Equipo / Origen", "Latencia", "CPU", "RAM", "Descripción"]
    ws.set_row(3, 25)
    anchos = [len(c) for c in columnas]
    for col_idx, col_name in enumerate(columnas):
        ws.write(3, col_idx, col_name, fmt_header)

    for idx_fila, reg in enumerate(filas_exportar):
        row_idx = 4 + idx_fila
        fecha_str = timezone.localtime(reg.fecha_hora).strftime("%d/%m/%Y %H:%M:%S")
        lat_val = f"{reg.tiempo_ms} ms" if reg.tiempo_ms is not None else "—"
        cpu_val = f"{reg.cpu_uso}%" if reg.cpu_uso is not None else "—"
        ram_val = f"{reg.ram_uso}%" if reg.ram_uso is not None else "—"
        fila = [
            reg.id,
            fecha_str,
            _sanitizar_celda_excel(reg.severidad),
            _sanitizar_celda_excel(reg.get_modulo_display() if hasattr(reg, "get_modulo_display") else reg.modulo),
            _sanitizar_celda_excel(reg.funcion_alias),
            _sanitizar_celda_excel(reg.usuario_str or "Sistema"),
            _sanitizar_celda_excel(reg.rol_usuario),
            _sanitizar_celda_excel(reg.origen_legible),
            lat_val,
            cpu_val,
            ram_val,
            _sanitizar_celda_excel(reg.descripcion),
        ]
        for col_idx, val in enumerate(fila):
            if col_idx == 2:
                if reg.severidad == SEV_CRITICAL:
                    fmt = fmt_crit
                elif reg.severidad == SEV_WARNING:
                    fmt = fmt_warn
                else:
                    fmt = fmt_info
            else:
                fmt = fmt_celda
            ws.write(row_idx, col_idx, val, fmt)
            largo = len(str(val or ""))
            if largo > anchos[col_idx]:
                anchos[col_idx] = largo

    for col_idx, max_len in enumerate(anchos):
        ws.set_column(col_idx, col_idx, min(max(max_len + 3, 10), 60))

    wb.close()
    output.seek(0)

    try:
        from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
        registrar_evento_seguridad(
            request=request,
            modulo=MOD_SISTEMA,
            severidad=SEV_INFO,
            accion="AUDITORIA_EXPORTADA",
            descripcion=f"El administrador '{request.user.username}' exportó la bitácora a Excel ({len(filas_exportar)} registros).",
            usuario=request.user,
            detalles={"tab": tab, "registros_exportados": len(filas_exportar)},
        )
    except Exception:
        logger.warning("No se pudo registrar la exportación de auditoría en bitácora", exc_info=True)

    filename = f"Auditoria_Actividades_ASIC_{ahora_local.strftime('%Y%m%d_%H%M%S')}.xlsx"
    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response

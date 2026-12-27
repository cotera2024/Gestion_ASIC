from datetime import datetime, timedelta
import os

from django.db.models import Q
from django.utils import timezone
from django.utils.html import escape
from django.utils.timezone import localtime

from hospital.models import Cargo, Comentario, Funciones, GradoInstruccion, Notificacion, RegistroSeguridad
from hospital.servicios.respaldos.automaticos import (
    AUTO_BACKUP_DIR,
    calcular_proximo_respaldo,
    obtener_config_backup_auto,
)
from hospital.servicios.seguridad.consultas import _obtener_ips_bloqueadas


def _verificar_salud_catalogos():
    total_grados = GradoInstruccion.objects.count()
    total_cargos = Cargo.objects.count()
    total_funciones = Funciones.objects.count()

    cargos_sin_grados = [c.nombre for c in Cargo.objects.filter(grado__isnull=True)]
    cargos_sin_funciones = [c.nombre for c in Cargo.objects.filter(funciones__isnull=True)]

    alertas = []
    if total_grados == 0:
        alertas.append("<strong>No hay grados de instrucción</strong> registrados en el sistema.")
    if total_cargos == 0:
        alertas.append("<strong>No hay cargos</strong> registrados en el sistema.")
    if total_funciones == 0:
        alertas.append("<strong>No hay funciones laborales</strong> registradas en el sistema.")
    if cargos_sin_grados:
        alertas.append(f"Cargos sin grado de instrucción asignado: <strong>{', '.join(cargos_sin_grados[:4])}</strong>")
    if cargos_sin_funciones:
        alertas.append(f"Cargos sin funciones específicas asignadas: <strong>{', '.join(cargos_sin_funciones[:4])}</strong>")

    color_borde = "#ffb300" if alertas else "#00e676"
    titulo_badge = "CATÁLOGOS CON OBSERVACIONES" if alertas else "CATÁLOGOS SALUDABLES"
    color_badge = "#ffb300" if alertas else "#00e676"

    items_alertas_html = "".join([f"<li style='margin-bottom:6px;'>{a}</li>" for a in alertas]) if alertas else "<li style='color:#81c784;'>Todos los cargos, grados y funciones se encuentran correctamente asignados y coherentes.</li>"

    return f"""
    <div class="ia-catalog-card mb-4" style="background: rgba(10,25,45,0.92); border: 2px solid {color_borde}; border-radius: 18px; padding: 22px; box-shadow: 0 10px 35px rgba(0,0,0,0.4);">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 14px; border-bottom: 1px solid rgba(255,255,255,0.1); padding-bottom: 10px; flex-wrap: wrap; gap: 10px;">
            <div style="color: {color_borde}; font-weight: 700; font-size: 1.2em;">
                <i class="fas fa-sitemap me-2"></i> Diagnóstico de Catálogos Institucionales
            </div>
            <span style="font-size: 0.85rem; background: {color_badge}22; color: {color_badge}; padding: 4px 14px; border-radius: 20px; font-weight: bold; border: 1px solid {color_badge};">
                {titulo_badge}
            </span>
        </div>
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; margin-bottom: 16px;">
            <div style="background: rgba(0,229,255,0.08); border: 1px solid rgba(0,229,255,0.25); border-radius: 10px; padding: 10px; text-align: center;">
                <div style="font-size: 0.75em; color: #80deea; text-transform: uppercase;">Grados</div>
                <div style="font-size: 1.3em; font-weight: 800; color: #fff;">{total_grados}</div>
            </div>
            <div style="background: rgba(41,121,255,0.08); border: 1px solid rgba(41,121,255,0.25); border-radius: 10px; padding: 10px; text-align: center;">
                <div style="font-size: 0.75em; color: #82b1ff; text-transform: uppercase;">Cargos</div>
                <div style="font-size: 1.3em; font-weight: 800; color: #fff;">{total_cargos}</div>
            </div>
            <div style="background: rgba(0,230,118,0.08); border: 1px solid rgba(0,230,118,0.25); border-radius: 10px; padding: 10px; text-align: center;">
                <div style="font-size: 0.75em; color: #b9f6ca; text-transform: uppercase;">Funciones</div>
                <div style="font-size: 1.3em; font-weight: 800; color: #fff;">{total_funciones}</div>
            </div>
        </div>
        <div style="background: rgba(0,0,0,0.3); border-radius: 10px; padding: 14px; margin-bottom: 16px;">
            <ul style="margin: 0; padding-left: 20px; color: #e0e0e0; font-size: 0.95em; line-height: 1.6;">
                {items_alertas_html}
            </ul>
        </div>
        <div style="display:flex; gap:10px; flex-wrap:wrap;">
            <a href="/configurar-plantel/" class="btn btn-sm btn-info" style="border-radius: 20px; padding: 6px 18px; font-weight: 600; text-decoration: none;">
                <i class="fas fa-cog me-1"></i> Abrir Catálogo del Plantel
            </a>
        </div>
    </div>
    """


def obtener_resumen_monitor_fallas():
    from hospital.servicios.seguridad.constantes import ACCIONES_FUERZA_BRUTA
    ahora = timezone.now()
    hoy_inicio = timezone.localtime(ahora).replace(hour=0, minute=0, second=0, microsecond=0)
    hace_7_dias = ahora - timedelta(days=7)

    criticos_hoy = RegistroSeguridad.objects.filter(
        severidad="CRITICAL",
        fecha_hora__gte=hoy_inicio
    ).count()

    fuerza_bruta_semana = RegistroSeguridad.objects.filter(
        accion__in=ACCIONES_FUERZA_BRUTA,
        fecha_hora__gte=hace_7_dias
    ).count()

    advertencias_semana = RegistroSeguridad.objects.filter(
        severidad="WARNING",
        fecha_hora__gte=hace_7_dias
    ).count()

    try:
        ips_bloqueadas = _obtener_ips_bloqueadas()
    except Exception:
        ips_bloqueadas = []

    incidentes_qs = RegistroSeguridad.objects.filter(
        Q(severidad__in=["WARNING", "CRITICAL"]) | Q(modulo="amenaza")
    ).order_by("-fecha_hora")[:6]

    if not incidentes_qs.exists():
        incidentes_qs = RegistroSeguridad.objects.order_by("-fecha_hora")[:6]

    filas_eventos = []
    for inc in incidentes_qs:
        color_sev = "#ff4d4d" if inc.severidad == "CRITICAL" else ("#ffc107" if inc.severidad == "WARNING" else "#00e5ff")
        hora_str = localtime(inc.fecha_hora).strftime("%d/%m/%Y %I:%M %p")
        desc = escape(inc.descripcion[:90] + ("..." if len(inc.descripcion) > 90 else ""))
        filas_eventos.append(f"""
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.06); font-size: 0.9em;">
            <td style="padding: 8px 10px; color: #b0bec5; white-space: nowrap;">{hora_str}</td>
            <td style="padding: 8px 10px;">
                <span style="background: rgba({ '255,77,77' if inc.severidad == 'CRITICAL' else ('255,193,7' if inc.severidad == 'WARNING' else '0,229,255') },0.18); color: {color_sev}; padding: 2px 8px; border-radius: 12px; font-weight: bold; font-size: 0.8em; border: 1px solid {color_sev};">
                    {escape(inc.severidad)}
                </span>
            </td>
            <td style="padding: 8px 10px; color: #fff; font-weight: 600;">{escape(inc.accion_legible or inc.accion)}</td>
            <td style="padding: 8px 10px; color: #81d4fa;">{escape(inc.ip_address)}</td>
            <td style="padding: 8px 10px; color: #e0f7fa;">{desc}</td>
        </tr>
        """)

    bloqueo_badge = f"<span style='color:#ff4d4d; font-weight:bold;'>{len(ips_bloqueadas)} Activa(s)</span>" if ips_bloqueadas else "<span style='color:#28a745; font-weight:bold;'>0 (Limpio)</span>"

    html_card = f"""
    <div class="ia-security-monitor-card mb-4" style="background: rgba(10,25,45,0.92); border: 2px solid #00e5ff; border-radius: 18px; padding: 22px; box-shadow: 0 10px 35px rgba(0,229,255,0.25);">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 15px; border-bottom: 1px solid rgba(0,229,255,0.25); padding-bottom: 10px; flex-wrap: wrap; gap: 10px;">
            <div style="color: #00e5ff; font-weight: 700; font-size: 1.2em;">
                <i class="fas fa-shield-virus me-2"></i> Monitor de Seguridad y Fallas del Sistema
            </div>
            <span style="font-size: 0.85rem; background: rgba(0,229,255,0.15); color: #00e5ff; padding: 4px 14px; border-radius: 20px; font-weight: bold; border: 1px solid #00e5ff;">
                <i class="fas fa-circle me-1 text-success"></i> SISTEMA ACTIVO
            </span>
        </div>

        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 12px; margin-bottom: 18px;">
            <div style="background: rgba(255,77,77,0.1); border: 1px solid rgba(255,77,77,0.3); border-radius: 12px; padding: 12px; text-align: center;">
                <div style="font-size: 0.78em; color: #ff8a80; text-transform: uppercase; font-weight: bold;">Críticos Hoy</div>
                <div style="font-size: 1.5em; font-weight: 800; color: {'#ff4d4d' if criticos_hoy > 0 else '#81c784'};">{criticos_hoy}</div>
            </div>
            <div style="background: rgba(255,193,7,0.1); border: 1px solid rgba(255,193,7,0.3); border-radius: 12px; padding: 12px; text-align: center;">
                <div style="font-size: 0.78em; color: #ffe082; text-transform: uppercase; font-weight: bold;">Fuerza Bruta (7d)</div>
                <div style="font-size: 1.5em; font-weight: 800; color: {'#ffb300' if fuerza_bruta_semana > 0 else '#81c784'};">{fuerza_bruta_semana}</div>
            </div>
            <div style="background: rgba(255,193,7,0.1); border: 1px solid rgba(255,193,7,0.3); border-radius: 12px; padding: 12px; text-align: center;">
                <div style="font-size: 0.78em; color: #ffe082; text-transform: uppercase; font-weight: bold;">Advertencias (7d)</div>
                <div style="font-size: 1.5em; font-weight: 800; color: #ffca28;">{advertencias_semana}</div>
            </div>
            <div style="background: rgba(0,229,255,0.1); border: 1px solid rgba(0,229,255,0.3); border-radius: 12px; padding: 12px; text-align: center;">
                <div style="font-size: 0.78em; color: #80deea; text-transform: uppercase; font-weight: bold;">IPs Bloqueadas</div>
                <div style="font-size: 1.3em; font-weight: 800; margin-top: 4px;">{bloqueo_badge}</div>
            </div>
        </div>

        <div style="color: #b2ebf2; font-weight: 600; font-size: 0.95em; margin-bottom: 8px;">
            <i class="fas fa-list-ul me-1"></i> Registros e Incidentes Recientes:
        </div>
        <div style="overflow-x: auto; background: rgba(0,0,0,0.4); border-radius: 12px; border: 1px solid rgba(255,255,255,0.1); margin-bottom: 18px;">
            <table style="width: 100%; text-align: left; border-collapse: collapse;">
                <thead>
                    <tr style="border-bottom: 1px solid rgba(0,229,255,0.25); color: #00e5ff; font-size: 0.85em;">
                        <th style="padding: 8px 10px;">Fecha / Hora</th>
                        <th style="padding: 8px 10px;">Severidad</th>
                        <th style="padding: 8px 10px;">Acción</th>
                        <th style="padding: 8px 10px;">IP Origen</th>
                        <th style="padding: 8px 10px;">Descripción</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(filas_eventos) if filas_eventos else '<tr><td colspan="5" style="padding:15px; text-align:center; color:#81c784;">No se han detectado incidentes o fallas registradas.</td></tr>'}
                </tbody>
            </table>
        </div>

        <div style="display: flex; gap: 10px; flex-wrap: wrap;">
            <a href="/monitor-seguridad/" class="btn btn-sm btn-info" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                <i class="fas fa-shield-alt me-1"></i> Abrir Monitor de Seguridad
            </a>
            <a href="/monitor-seguridad/?tab=incidentes" class="btn btn-sm btn-outline-warning" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                <i class="fas fa-exclamation-triangle me-1"></i> Ver Incidentes
            </a>
            <a href="/monitor-seguridad/exportar-excel/" class="btn btn-sm btn-outline-success" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                <i class="fas fa-file-excel me-1"></i> Exportar Auditoría Excel
            </a>
        </div>
    </div>
    """
    return {
        "criticos_hoy": criticos_hoy,
        "fuerza_bruta_semana": fuerza_bruta_semana,
        "advertencias_semana": advertencias_semana,
        "ips_bloqueadas": ips_bloqueadas,
        "html": html_card
    }


def obtener_resumen_notificaciones():
    total = Notificacion.objects.count()
    no_leidas = Notificacion.objects.filter(leido=False).count()

    conteo = {
        "jubilacion": Notificacion.objects.filter(tipo="jubilacion").count(),
        "reposo": Notificacion.objects.filter(tipo="reposo").count(),
        "suspendidos": Notificacion.objects.filter(tipo="suspendidos").count(),
        "cumpleanos": Notificacion.objects.filter(tipo="cumpleanos").count(),
        "backup": Notificacion.objects.filter(tipo="backup").count(),
        "seguridad": Notificacion.objects.filter(tipo="seguridad").count(),
    }

    ultimas_qs = Notificacion.objects.order_by("-fecha_creacion")[:6]
    items_html = []
    mapa_iconos = {
        "jubilacion": ("fa-user-clock", "#ffca28"),
        "reposo": ("fa-user-injured", "#ff7043"),
        "suspendidos": ("fa-ban", "#ef5350"),
        "cumpleanos": ("fa-birthday-cake", "#ec407a"),
        "backup": ("fa-database", "#26c6da"),
        "seguridad": ("fa-shield-alt", "#ab47bc"),
        "otro": ("fa-bell", "#78909c")
    }

    for n in ultimas_qs:
        icono, color = mapa_iconos.get(n.tipo, ("fa-bell", "#00e5ff"))
        f_str = localtime(n.fecha_creacion).strftime("%d/%m/%Y %I:%M %p")
        estado_badge = "<span style='color:#00e5ff; font-size:0.75em; background:rgba(0,229,255,0.15); padding:2px 8px; border-radius:10px;'>NUEVA</span>" if not n.leido else "<span style='color:#9e9e9e; font-size:0.75em;'>Leída</span>"
        items_html.append(f"""
        <div style="display:flex; align-items:flex-start; gap:12px; padding:10px 14px; background:rgba(255,255,255,0.03); border-radius:10px; margin-bottom:8px; border-left:3px solid {color};">
            <div style="font-size:1.2em; color:{color}; padding-top:2px;">
                <i class="fas {icono}"></i>
            </div>
            <div style="flex:1;">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <strong style="color:#fff; font-size:0.95em;">{escape(n.titulo)}</strong>
                    <div>{estado_badge}</div>
                </div>
                <div style="color:#cfd8dc; font-size:0.88em; margin:3px 0;">{escape(n.mensaje)}</div>
                <div style="color:#78909c; font-size:0.78em;"><i class="far fa-clock me-1"></i> {f_str}</div>
            </div>
        </div>
        """)

    html_card = f"""
    <div class="ia-notifications-card mb-4" style="background: rgba(10,25,45,0.92); border: 2px solid #ffca28; border-radius: 18px; padding: 22px; box-shadow: 0 10px 35px rgba(255,202,40,0.2);">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 15px; border-bottom: 1px solid rgba(255,202,40,0.25); padding-bottom: 10px; flex-wrap: wrap; gap: 10px;">
            <div style="color: #ffca28; font-weight: 700; font-size: 1.2em;">
                <i class="fas fa-bell me-2"></i> Centro de Notificaciones y Alertas ASIC
            </div>
            <span style="font-size: 0.85rem; background: rgba(255,202,40,0.15); color: #ffe082; padding: 4px 14px; border-radius: 20px; font-weight: bold; border: 1px solid #ffca28;">
                {no_leidas} PENDIENTES DE LECTURA
            </span>
        </div>

        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 10px; margin-bottom: 18px;">
            <div style="background: rgba(255,202,40,0.1); border: 1px solid rgba(255,202,40,0.3); border-radius: 10px; padding: 10px; text-align: center;">
                <div style="font-size: 0.75em; color: #ffe082; font-weight: bold;">Jubilaciones</div>
                <div style="font-size: 1.3em; font-weight: 800; color: #fff;">{conteo['jubilacion']}</div>
            </div>
            <div style="background: rgba(255,112,67,0.1); border: 1px solid rgba(255,112,67,0.3); border-radius: 10px; padding: 10px; text-align: center;">
                <div style="font-size: 0.75em; color: #ffab91; font-weight: bold;">Reposos</div>
                <div style="font-size: 1.3em; font-weight: 800; color: #fff;">{conteo['reposo']}</div>
            </div>
            <div style="background: rgba(239,83,80,0.1); border: 1px solid rgba(239,83,80,0.3); border-radius: 10px; padding: 10px; text-align: center;">
                <div style="font-size: 0.75em; color: #ef9a9a; font-weight: bold;">Suspendidos</div>
                <div style="font-size: 1.3em; font-weight: 800; color: #fff;">{conteo['suspendidos']}</div>
            </div>
            <div style="background: rgba(236,64,122,0.1); border: 1px solid rgba(236,64,122,0.3); border-radius: 10px; padding: 10px; text-align: center;">
                <div style="font-size: 0.75em; color: #f48fb1; font-weight: bold;">Cumpleaños</div>
                <div style="font-size: 1.3em; font-weight: 800; color: #fff;">{conteo['cumpleanos']}</div>
            </div>
            <div style="background: rgba(38,198,218,0.1); border: 1px solid rgba(38,198,218,0.3); border-radius: 10px; padding: 10px; text-align: center;">
                <div style="font-size: 0.75em; color: #80deea; font-weight: bold;">Respaldos</div>
                <div style="font-size: 1.3em; font-weight: 800; color: #fff;">{conteo['backup']}</div>
            </div>
        </div>

        <div style="color: #ffe082; font-weight: 600; font-size: 0.95em; margin-bottom: 10px;">
            <i class="fas fa-inbox me-1"></i> Últimas Notificaciones Registradas:
        </div>
        <div style="margin-bottom: 18px;">
            {''.join(items_html) if items_html else '<div style="color:#81c784; padding:15px; text-align:center;">No hay notificaciones registradas.</div>'}
        </div>

        <div style="display: flex; gap: 10px; flex-wrap: wrap;">
            <a href="/notificaciones/" class="btn btn-sm btn-warning" style="font-weight: 700; color:#1a202c; border-radius: 20px; padding: 6px 18px; text-decoration: none;">
                <i class="fas fa-bell me-1"></i> Ver Todas las Notificaciones ({total})
            </a>
            <a href="/configuracion-notificaciones/" class="btn btn-sm btn-outline-light" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                <i class="fas fa-sliders-h me-1"></i> Configurar Reglas de Alertas
            </a>
        </div>
    </div>
    """
    return {
        "total": total,
        "no_leidas": no_leidas,
        "conteo": conteo,
        "html": html_card
    }


def obtener_resumen_bunker_respaldo():
    config = obtener_config_backup_auto()
    os.makedirs(AUTO_BACKUP_DIR, exist_ok=True)

    archivos_zip = []
    if os.path.exists(AUTO_BACKUP_DIR):
        archivos_zip = [
            f for f in os.listdir(AUTO_BACKUP_DIR)
            if f.startswith("ASIC_AUTO_") and f.endswith(".zip")
        ]
        archivos_zip.sort(key=lambda x: os.path.getmtime(os.path.join(AUTO_BACKUP_DIR, x)), reverse=True)

    total_backups = len(archivos_zip)
    ultimo_backup = archivos_zip[0] if archivos_zip else None

    ultimo_txt = "Ninguno registrado"
    tamano_ultimo = "0 MB"
    tamano_total_mb = 0

    for arc in archivos_zip:
        rz = os.path.join(AUTO_BACKUP_DIR, arc)
        try:
            tamano_total_mb += os.path.getsize(rz) / (1024 * 1024)
        except Exception:
            pass

    if ultimo_backup:
        rz_ult = os.path.join(AUTO_BACKUP_DIR, ultimo_backup)
        mtime = os.path.getmtime(rz_ult)
        ultimo_txt = datetime.fromtimestamp(mtime).strftime("%d/%m/%Y, %I:%M %p")
        tamano_ultimo = f"{round(os.path.getsize(rz_ult) / (1024 * 1024), 2)} MB"

    proximo_calc = calcular_proximo_respaldo(config.get("hora_ejecucion", "02:00"))
    drive_activo = config.get("subir_drive", False)
    drive_badge = "<span style='color:#28a745; font-weight:bold;'>Conectado / Habilitado</span>" if drive_activo else "<span style='color:#ffe082;'>Modo Local</span>"

    html_card = f"""
    <div class="ia-bunker-card mb-4" style="background: rgba(10,25,45,0.92); border: 2px solid #00e676; border-radius: 18px; padding: 22px; box-shadow: 0 10px 35px rgba(0,230,118,0.25);">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 15px; border-bottom: 1px solid rgba(0,230,118,0.25); padding-bottom: 10px; flex-wrap: wrap; gap: 10px;">
            <div style="color: #00e676; font-weight: 700; font-size: 1.2em;">
                <i class="fas fa-shield-alt me-2"></i> Respaldos
            </div>
            <span style="font-size: 0.85rem; background: rgba(0,230,118,0.15); color: #00e676; padding: 4px 14px; border-radius: 20px; font-weight: bold; border: 1px solid #00e676;">
                <i class="fas fa-check-circle me-1"></i> ACTIVOS
            </span>
        </div>

        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 12px; margin-bottom: 18px;">
            <div style="background: rgba(0,230,118,0.1); border: 1px solid rgba(0,230,118,0.3); border-radius: 12px; padding: 12px; text-align: center;">
                <div style="font-size: 0.78em; color: #a5d6a7; text-transform: uppercase; font-weight: bold;">Total Respaldos</div>
                <div style="font-size: 1.5em; font-weight: 800; color: #fff;">{total_backups}</div>
            </div>
            <div style="background: rgba(0,229,255,0.1); border: 1px solid rgba(0,229,255,0.3); border-radius: 12px; padding: 12px; text-align: center;">
                <div style="font-size: 0.78em; color: #80deea; text-transform: uppercase; font-weight: bold;">Último Respaldo</div>
                <div style="font-size: 1.05em; font-weight: 700; color: #fff; margin-top: 4px;">{ultimo_txt}</div>
            </div>
            <div style="background: rgba(255,193,7,0.1); border: 1px solid rgba(255,193,7,0.3); border-radius: 12px; padding: 12px; text-align: center;">
                <div style="font-size: 0.78em; color: #ffe082; text-transform: uppercase; font-weight: bold;">Tamaño Último</div>
                <div style="font-size: 1.3em; font-weight: 800; color: #ffca28;">{tamano_ultimo}</div>
            </div>
            <div style="background: rgba(41,121,255,0.1); border: 1px solid rgba(41,121,255,0.3); border-radius: 12px; padding: 12px; text-align: center;">
                <div style="font-size: 0.78em; color: #82b1ff; text-transform: uppercase; font-weight: bold;">Google Drive</div>
                <div style="font-size: 1.05em; font-weight: 700; margin-top: 4px;">{drive_badge}</div>
            </div>
        </div>

        <div style="background: rgba(0,0,0,0.35); border: 1px solid rgba(255,255,255,0.08); border-radius: 12px; padding: 14px 18px; margin-bottom: 18px; color: #cfd8dc; font-size: 0.95em; line-height: 1.6;">
            <div><i class="fas fa-clock text-warning me-2"></i> <strong>Próximo Respaldo Programado:</strong> {proximo_calc}</div>
            <div><i class="fas fa-hdd text-info me-2"></i> <strong>Espacio en Disco Ocupado:</strong> {round(tamano_total_mb, 2)} MB</div>
        </div>

        <div style="display: flex; gap: 10px; flex-wrap: wrap;">
            <a href="/monitor-respaldos/" class="btn btn-sm btn-success" style="font-weight: 700; border-radius: 20px; padding: 6px 18px; text-decoration: none;">
                <i class="fas fa-desktop me-1"></i> Abrir Monitor de Respaldos
            </a>
            <a href="/respaldos/local/" class="btn btn-sm btn-outline-info" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                <i class="fas fa-cloud-upload-alt me-1"></i> Respaldo manual y nube
            </a>
        </div>
    </div>
    """
    return {
        "total": total_backups,
        "ultimo_txt": ultimo_txt,
        "tamano_ultimo": tamano_ultimo,
        "espacio_mb": round(tamano_total_mb, 2),
        "proximo": proximo_calc,
        "html": html_card
    }


def obtener_resumen_moderacion_comentarios():
    comentarios_qs = Comentario.objects.select_related('noticia').order_by('-creado')[:6]
    total_comentarios = Comentario.objects.count()

    filas = []
    for c in comentarios_qs:
        autor = c.nombre if c.nombre else "Anónimo"
        noticia_tit = escape(c.noticia.titulo[:40] + ("..." if len(c.noticia.titulo) > 40 else ""))
        texto_c = escape((c.contenido or "")[:90] + ("..." if len(c.contenido or "") > 90 else ""))
        f_str = localtime(c.creado).strftime("%d/%m/%Y %I:%M %p") if c.creado else "-"
        filas.append(f"""
        <tr style="border-bottom: 1px solid rgba(255,255,255,0.06); font-size: 0.9em;">
            <td style="padding: 8px 10px; color: #00e5ff; font-weight: 600;">{escape(autor)}</td>
            <td style="padding: 8px 10px; color: #b0bec5; white-space: nowrap;">{f_str}</td>
            <td style="padding: 8px 10px; color: #fff;">{texto_c}</td>
            <td style="padding: 8px 10px; color: #81d4fa;"><a href="/noticias/{c.noticia.id}/" target="_blank" style="color:#00e5ff; text-decoration:underline;">{noticia_tit}</a></td>
            <td style="padding: 8px 10px; text-align: center;">
                <button type="button" onclick="if(confirm('¿Seguro que deseas eliminar este comentario?')){{const b=this,tk=(document.querySelector('input[name=csrfmiddlewaretoken]')||{{}}).value||'';fetch('/noticias/comentarios/eliminar/{c.id}/',{{method:'POST',headers:{{'X-CSRFToken':tk,'X-Requested-With':'XMLHttpRequest'}}}}).then(r=>r.json()).then(d=>{{if(d.status==='ok')b.closest('tr').remove();}});}}" class="btn btn-sm btn-outline-danger" style="padding: 2px 8px; border-radius: 10px; font-size: 0.8em;" title="Eliminar comentario">
                    <i class="fas fa-trash-alt"></i>
                </button>
            </td>
        </tr>
        """)

    html_card = f"""
    <div class="ia-moderation-card mb-4" style="background: rgba(10,25,45,0.92); border: 2px solid #e040fb; border-radius: 18px; padding: 22px; box-shadow: 0 10px 35px rgba(224,64,251,0.25);">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom: 15px; border-bottom: 1px solid rgba(224,64,251,0.25); padding-bottom: 10px; flex-wrap: wrap; gap: 10px;">
            <div style="color: #e040fb; font-weight: 700; font-size: 1.2em;">
                <i class="fas fa-comments me-2"></i> Moderador del Portal &bull; Comentarios Recientes
            </div>
            <span style="font-size: 0.85rem; background: rgba(224,64,251,0.15); color: #ea80fc; padding: 4px 14px; border-radius: 20px; font-weight: bold; border: 1px solid #e040fb;">
                TOTAL: {total_comentarios} COMENTARIOS
            </span>
        </div>

        <div style="overflow-x: auto; background: rgba(0,0,0,0.35); border-radius: 12px; border: 1px solid rgba(255,255,255,0.1); margin-bottom: 18px;">
            <table style="width: 100%; text-align: left; border-collapse: collapse;">
                <thead>
                    <tr style="border-bottom: 1px solid rgba(224,64,251,0.3); color: #ea80fc; font-size: 0.85em; text-transform: uppercase;">
                        <th style="padding: 8px 10px;">Usuario</th>
                        <th style="padding: 8px 10px;">Fecha</th>
                        <th style="padding: 8px 10px;">Comentario</th>
                        <th style="padding: 8px 10px;">Noticia</th>
                        <th style="padding: 8px 10px; text-align:center;">Acción</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(filas) if filas else '<tr><td colspan="5" style="padding:15px; text-align:center; color:#81c784;">No hay comentarios registrados en las noticias.</td></tr>'}
                </tbody>
            </table>
        </div>

        <div style="display: flex; gap: 10px; flex-wrap: wrap;">
            <a href="/noticias/" class="btn btn-sm btn-outline-light" style="font-weight: 600; border-radius: 20px; padding: 6px 18px; text-decoration: none;">
                <i class="fas fa-newspaper me-1"></i> Ir al Portal de Noticias
            </a>
            <a href="/noticias/admin/" class="btn btn-sm btn-secondary" style="font-weight: 600; border-radius: 20px; padding: 6px 18px; text-decoration: none;">
                <i class="fas fa-cogs me-1"></i> Panel de Administración de Noticias
            </a>
        </div>
    </div>
    """
    return {
        "total": total_comentarios,
        "html": html_card
    }

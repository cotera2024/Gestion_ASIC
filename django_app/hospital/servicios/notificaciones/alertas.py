from datetime import date, datetime, timedelta
import logging

from dateutil.relativedelta import relativedelta
from django.core.cache import cache
from django.utils import timezone

from hospital.models import ConfiguracionNotificaciones, Notificacion, Trabajador
from hospital.nucleo.fechas import calcular_lapso
from hospital.servicios.notificaciones.resumen import invalidar_resumen_de_notificaciones

logger = logging.getLogger(__name__)

DIAS_REPOSO_PROLONGADO = 30
DIAS_SIN_RESPALDO = 7


def obtener_cumpleaneros():
    hoy = timezone.localdate()
    return Trabajador.objects.filter(
        fecha_nacimiento__month=hoy.month,
        fecha_nacimiento__day=hoy.day,
        estatus__in=["activo", "reposo", "suspendido", "incapacitado"]
    )


def _debe_ejecutar_alerta(tipo, dias_frecuencia, excluir_titulo_contiene=None, solo_titulo_contiene=None):
    qs = Notificacion.objects.filter(tipo=tipo)
    if excluir_titulo_contiene:
        qs = qs.exclude(titulo__icontains=excluir_titulo_contiene)
    if solo_titulo_contiene:
        qs = qs.filter(titulo__icontains=solo_titulo_contiene)
    ultima = qs.order_by('-fecha_creacion').first()
    if not ultima:
        return True
    fecha_ultima = timezone.localtime(ultima.fecha_creacion).date()
    return (timezone.localdate() - fecha_ultima).days >= dias_frecuencia


def _crear_si_no_esta_pendiente(tipo, titulo, mensaje, detalle_ids):
    if Notificacion.objects.filter(tipo=tipo, titulo=titulo, leido=False).exists():
        return False
    Notificacion.objects.create(titulo=titulo, mensaje=mensaje, tipo=tipo, detalle_ids=detalle_ids)
    return True


def _fecha_de_jubilacion(trabajador, config):
    meta = config.edad_jubilacion_hombre if trabajador.sexo == "M" else config.edad_jubilacion_mujer
    nacimiento = trabajador.fecha_nacimiento
    try:
        return date(nacimiento.year + meta, nacimiento.month, nacimiento.day)
    except ValueError:
        return date(nacimiento.year + meta, 2, 28)


def _alertas_de_jubilacion(config, hoy):
    if not _debe_ejecutar_alerta("jubilacion", getattr(config, "jubilacion_cada_dias", 7)):
        return False

    meses_anticipacion = getattr(config, "jubilacion_anticipacion_meses", 6)
    previa_activa = getattr(config, "jubilacion_previa_activada", True)
    cumplidos, proximos = [], []
    for t in (
        Trabajador.objects.filter(estatus__iexact="activo")
        .exclude(fecha_nacimiento__isnull=True)
        .only("id", "fecha_nacimiento", "sexo")
    ):
        fecha_meta = _fecha_de_jubilacion(t, config)
        if hoy >= fecha_meta:
            cumplidos.append(t.id)
        elif previa_activa and hoy >= fecha_meta - relativedelta(months=meses_anticipacion):
            proximos.append(t.id)

    creada = False
    if cumplidos:
        if len(cumplidos) == 1:
            t = Trabajador.objects.get(id=cumplidos[0])
            titulo = f"Jubilación - {t.nombres} {t.apellidos}"
            mensaje = f"El trabajador {t.nombres} {t.apellidos} ha alcanzado la edad legal de jubilación."
        else:
            titulo = f"{len(cumplidos)} trabajadores en edad de jubilación"
            mensaje = f"Hay {len(cumplidos)} trabajadores que han alcanzado la edad de jubilación."
        creada = _crear_si_no_esta_pendiente("jubilacion", titulo, mensaje, cumplidos)

    if proximos:
        if len(proximos) == 1:
            t = Trabajador.objects.get(id=proximos[0])
            fecha_meta = _fecha_de_jubilacion(t, config)
            dias_faltan = (fecha_meta - hoy).days
            meses_faltan = max(1, round(dias_faltan / 30.4))
            titulo = f"Jubilación Próxima ({meses_anticipacion}m) - {t.nombres} {t.apellidos}"
            mensaje = (
                f"El trabajador {t.nombres} {t.apellidos} cumplirá la edad de jubilación el {fecha_meta.strftime('%d/%m/%Y')} "
                f"(en aprox. {dias_faltan} días / ~{meses_faltan} meses). Se recomienda iniciar la tramitación de recaudos del IVSS."
            )
        else:
            titulo = f"Alerta Preventiva: {len(proximos)} trabajadores próximos a jubilación ({meses_anticipacion} meses)"
            mensaje = (
                f"Hay {len(proximos)} trabajadores que alcanzarán la edad de jubilación en los próximos {meses_anticipacion} meses. "
                "Revise los expedientes para tramitar recaudos con anticipación."
            )
        creada = _crear_si_no_esta_pendiente("jubilacion", titulo, mensaje, proximos) or creada
    return creada


def _alertas_de_reposo(config, hoy):
    creada = False
    if _debe_ejecutar_alerta("reposo", getattr(config, "reposo_cada_dias", 7), excluir_titulo_contiene="+30"):
        qs = Trabajador.objects.filter(estatus__iexact="reposo")
        ids = list(qs.values_list("id", flat=True))
        if ids:
            if len(ids) == 1:
                t = qs.first()
                titulo, mensaje = f"Reposo - {t.nombres} {t.apellidos}", "Trabajador en reposo."
            else:
                titulo, mensaje = "Reposos Activos", f"{len(ids)} trabajadores en reposo."
            creada = _crear_si_no_esta_pendiente("reposo", titulo, mensaje, ids) or creada

    if _debe_ejecutar_alerta("reposo", getattr(config, "reposo_cada_dias", 7), solo_titulo_contiene="+30"):
        prolongados = [
            t for t in Trabajador.objects.filter(estatus__iexact="reposo")
            .exclude(fecha_egreso__isnull=True)
            .only("id", "fecha_egreso", "_nombres_encrypted", "_apellidos_encrypted")
            if (hoy - t.fecha_egreso).days >= DIAS_REPOSO_PROLONGADO
        ]
        if prolongados:
            if len(prolongados) == 1:
                t = prolongados[0]
                titulo = f"Reposo Prolongado (+30 días) - {t.nombres} {t.apellidos}"
                mensaje = f"El trabajador {t.nombres} {t.apellidos} acumula {(hoy - t.fecha_egreso).days} días continuos en reposo médico. Requiere evaluación médica o revisión de estatus."
            else:
                titulo = f"Alerta Médica: {len(prolongados)} trabajadores con reposo de +30 días"
                mensaje = f"Hay {len(prolongados)} trabajadores que acumulan más de 30 días continuos en reposo médico."
            creada = _crear_si_no_esta_pendiente("reposo", titulo, mensaje, [t.id for t in prolongados]) or creada
    return creada


def _alerta_de_suspendidos(config):
    if not _debe_ejecutar_alerta("suspendidos", getattr(config, "suspendidos_cada_dias", 7)):
        return False
    ids = list(Trabajador.objects.filter(estatus__iexact="suspendido").values_list("id", flat=True))
    if not ids:
        return False
    return _crear_si_no_esta_pendiente(
        "suspendidos",
        f"Suspendidos - {len(ids)} trabajadores",
        "Verificar estatus.",
        ids,
    )


def _alerta_de_cumpleanos(hoy):
    cumpleaneros = obtener_cumpleaneros()
    ids = list(cumpleaneros.values_list("id", flat=True))
    if not ids:
        return False
    if len(ids) == 1:
        t = cumpleaneros.first()
        titulo = f"Cumpleaños - {t.nombres} {t.apellidos}"
        mensaje = f"Hoy {t.nombres} cumple {calcular_lapso(t.fecha_nacimiento)} años."
    else:
        titulo, mensaje = f"{len(ids)} trabajadores cumplen años hoy", "Ver detalles."
    if Notificacion.objects.filter(tipo="cumpleanos", titulo=titulo, fecha_creacion__date=hoy).exists():
        return False
    Notificacion.objects.create(titulo=titulo, mensaje=mensaje, tipo="cumpleanos", detalle_ids=ids)
    return True


def _dias_sin_respaldo(ultimo_str):
    if not ultimo_str:
        return DIAS_SIN_RESPALDO
    try:
        ahora_local = timezone.localtime().replace(tzinfo=None)
        dias = (ahora_local - datetime.strptime(ultimo_str, "%Y-%m-%d %H:%M:%S")).days
    except Exception:
        return DIAS_SIN_RESPALDO
    return dias if dias >= DIAS_SIN_RESPALDO else None


def _alerta_sin_respaldo():
    from hospital.servicios.respaldos.automaticos import obtener_config_backup_auto
    config = obtener_config_backup_auto()
    if config.get("enabled", True):
        return False
    dias = _dias_sin_respaldo(config.get("ultimo_respaldo"))
    if dias is None:
        return False

    titulo = "Advertencia: 7+ días sin Respaldo del Sistema"
    limite = timezone.now() - timedelta(days=DIAS_SIN_RESPALDO)
    if Notificacion.objects.filter(tipo="backup", titulo=titulo, fecha_creacion__gte=limite).exists():
        return False
    Notificacion.objects.create(
        titulo=titulo,
        mensaje=(
            f"El respaldo automático está DESACTIVADO y han transcurrido {dias} días "
            "sin generar ninguna copia de seguridad (local o en la nube). Se recomienda realizar un respaldo manual "
            "inmediatamente para resguardar la base de datos y expedientes."
        ),
        tipo="backup",
        detalle_ids={"tipo_detalle": "alerta_sin_backup", "dias_sin_backup": dias},
    )
    return True


def generar_notificaciones(forzar=False):
    hoy = timezone.localdate()
    candado = f"CANDADO_NOTIFICACIONES_{hoy.strftime('%Y%m%d')}"
    if not forzar and cache.get(candado):
        return False

    config = ConfiguracionNotificaciones.objects.first()
    if not config:
        return False

    creada = False
    if getattr(config, "jubilacion_activado", True):
        creada = _alertas_de_jubilacion(config, hoy) or creada
    if getattr(config, "reposo_activado", True):
        creada = _alertas_de_reposo(config, hoy) or creada
    if getattr(config, "suspendidos_activado", True):
        creada = _alerta_de_suspendidos(config) or creada
    if getattr(config, "cumpleanos_activado", True):
        creada = _alerta_de_cumpleanos(hoy) or creada
    if getattr(config, "backup_notificaciones_activado", True):
        try:
            creada = _alerta_sin_respaldo() or creada
        except Exception as e:
            logger.error(f"Error comprobando alerta de respaldos faltantes: {e}")

    if creada:
        invalidar_resumen_de_notificaciones()

    if not forzar:
        cache.set(candado, True, 86400)
    return creada


def limpiar_notificaciones_basura():
    limite = timezone.now() - timedelta(days=2)
    borradas, _ = Notificacion.objects.filter(tipo="cumpleanos", fecha_creacion__lt=limite).delete()
    if borradas:
        invalidar_resumen_de_notificaciones()

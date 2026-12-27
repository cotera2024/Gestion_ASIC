import logging
import time

from django.contrib.auth.models import User
from django.core.cache import cache

from hospital.servicios.seguridad.bitacora import crear_notificacion_seguridad, obtener_ip_cliente, registrar_evento_seguridad
from hospital.servicios.seguridad.constantes import MOD_AMENAZA, MOD_AUTH, MOD_EXPEDIENTES, SEV_CRITICAL, SEV_WARNING

logger = logging.getLogger(__name__)


def verificar_bloqueo(ip: str = None, username: str = None) -> tuple[bool, int, int]:
    ahora = time.time()
    ip_clean = (ip or "").strip()
    user_clean = (username or "").strip().lower()

    exp_ts_ip = cache.get(f"sec_blocked_{ip_clean}") if ip_clean else None
    exp_ts_user = cache.get(f"sec_blocked_user_{user_clean}") if user_clean else None

    candidatos = [ts for ts in (exp_ts_ip, exp_ts_user) if ts]
    if candidatos:
        max_exp = max(candidatos)
        restante_seg = int(max(0, max_exp - ahora))
        if restante_seg > 0:
            minutos = max(1, int(round(restante_seg / 60)))
            return True, minutos, restante_seg
        else:
            if exp_ts_ip and ip_clean:
                cache.delete(f"sec_blocked_{ip_clean}")
            if exp_ts_user and user_clean:
                cache.delete(f"sec_blocked_user_{user_clean}")

    return False, 0, 0


def registrar_intento_fallido_login(ip: str, username: str, request=None):
    try:
        ip_clean = (ip or "").strip()
        user_clean = (username or "").strip()

        es_admin = False
        if user_clean:
            user_obj = User.objects.filter(username__iexact=user_clean).first()
            if user_obj:
                es_admin = user_obj.is_superuser or user_obj.groups.filter(name="ADMIN").exists()
            elif user_clean.lower() == "admin":
                es_admin = True

        intentos_ip = 0
        if ip_clean:
            key_ip = f"sec_fails_{ip_clean}"
            intentos_ip = cache.get(key_ip, 0) + 1
            cache.set(key_ip, intentos_ip, timeout=300)

        intentos_user = 0
        if user_clean:
            key_user = f"sec_fails_user_{user_clean.lower()}"
            intentos_user = cache.get(key_user, 0) + 1
            cache.set(key_user, intentos_user, timeout=300)

        intentos_user_ip = 0
        if user_clean and ip_clean:
            key_user_ip = f"sec_fails_user_ip_{user_clean.lower()}_{ip_clean}"
            intentos_user_ip = cache.get(key_user_ip, 0) + 1
            cache.set(key_user_ip, intentos_user_ip, timeout=300)

        bloqueo_exp = time.time() + 900

        if intentos_user >= 3 and not es_admin:
            cache.set(f"sec_blocked_user_{user_clean.lower()}", bloqueo_exp, timeout=900)

            notif_guard_key = f"sec_notified_sup_{user_clean.lower()}"
            if not cache.get(notif_guard_key):
                cache.set(notif_guard_key, True, timeout=900)
                registrar_evento_seguridad(
                    request=request,
                    modulo=MOD_AUTH,
                    severidad=SEV_CRITICAL,
                    accion="FUERZA_BRUTA_SUPERVISOR",
                    descripcion=f"Se detectaron 3 intentos fallidos consecutivos para el supervisor '{user_clean}' desde el equipo {ip_clean}. Su cuenta ha sido bloqueada preventivamente durante 15 minutos. El acceso para otros usuarios permanece disponible.",
                    usuario=user_clean,
                    ip=ip_clean,
                    detalles={
                        "intentos": intentos_user,
                        "bloqueo_minutos": 15,
                        "cuenta_atacada": user_clean,
                        "tipo_cuenta": "Supervisor",
                        "ip": ip_clean,
                    }
                )
                crear_notificacion_seguridad(
                    f"Supervisor Bloqueado: 3 Intentos Fallidos ({user_clean})",
                    f"La cuenta del supervisor '{user_clean}' fue bloqueada temporalmente durante 15 minutos por superar 3 intentos fallidos desde el equipo {ip_clean}. La terminal permanece accesible para el administrador.",
                    severidad=SEV_CRITICAL
                )
                logger.warning(f"[SECURITY] Cuenta de supervisor '{user_clean}' bloqueada por 15 minutos (IP libre)")

        elif (intentos_user_ip >= 3 and es_admin) or (intentos_ip >= 5) or (es_admin and intentos_user >= 15):
            if ip_clean:
                cache.set(f"sec_blocked_{ip_clean}", bloqueo_exp, timeout=900)
            if user_clean and (not es_admin or intentos_user >= 15):
                cache.set(f"sec_blocked_user_{user_clean.lower()}", bloqueo_exp, timeout=900)

            notif_guard_key = f"sec_notified_admin_{ip_clean}_{user_clean.lower()}"
            if not cache.get(notif_guard_key):
                cache.set(notif_guard_key, True, timeout=900)
                nombre_cuenta = user_clean if user_clean else "Administrador"
                registrar_evento_seguridad(
                    request=request,
                    modulo=MOD_AUTH,
                    severidad=SEV_CRITICAL,
                    accion="FUERZA_BRUTA_ADMIN",
                    descripcion=f"Se detectaron 3 intentos fallidos consecutivos para la cuenta administrativa '{nombre_cuenta}' desde el equipo {ip_clean}. Acceso y terminal bloqueados preventivamente durante 15 minutos.",
                    usuario=nombre_cuenta,
                    ip=ip_clean,
                    detalles={
                        "intentos": max(intentos_ip, intentos_user),
                        "bloqueo_minutos": 15,
                        "cuenta_atacada": nombre_cuenta,
                        "tipo_cuenta": "ADMIN",
                        "ip": ip_clean,
                    }
                )
                crear_notificacion_seguridad(
                    f"Bloqueo Crítico: 3 Intentos Fallidos ({nombre_cuenta})",
                    f"El usuario administrativo '{nombre_cuenta}' y el equipo {ip_clean} han sido bloqueados temporalmente durante 15 minutos por seguridad institucional.",
                    severidad=SEV_CRITICAL
                )
                logger.warning(f"[SECURITY] Cuenta '{nombre_cuenta}' y equipo '{ip_clean}' bloqueados por 15 minutos")
    except Exception as e:
        logger.error(f"[SECURITY] Error en registrar_intento_fallido_login: {e}")


def limpiar_intentos_login(ip: str = None, username: str = None):
    try:
        if ip and ip.strip():
            cache.delete(f"sec_fails_{ip.strip()}")
            cache.delete(f"sec_blocked_{ip.strip()}")
        if username and username.strip():
            u_clean = username.strip().lower()
            cache.delete(f"sec_fails_user_{u_clean}")
            if ip and ip.strip():
                cache.delete(f"sec_fails_user_ip_{u_clean}_{ip.strip()}")
            cache.delete(f"sec_blocked_user_{u_clean}")
    except Exception:
        pass


def registrar_acceso_403_anomalo(ip: str, path: str, request=None):
    try:
        key = f"sec_403_{ip}"
        contador = cache.get(key, 0) + 1
        cache.set(key, contador, timeout=120)

        if contador == 4:
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_AMENAZA,
                severidad=SEV_CRITICAL,
                accion="ESCANEO_RUTAS_DETECTADO",
                descripcion=f"Ráfaga de accesos denegados (HTTP 403) detectada desde {ip}. Posible escaneo de rutas no autorizadas.",
                ip=ip,
                detalles={"contador": contador, "ruta_reciente": path[:200]}
            )
            crear_notificacion_seguridad(
                "Alerta de Seguridad: Posible Escaneo de Rutas",
                f"Se han detectado múltiples accesos denegados (403) consecutivos desde la IP {ip} intentando explorar rutas protegidas del sistema.",
                severidad=SEV_CRITICAL
            )
    except Exception as e:
        logger.error(f"[SECURITY] Error en registrar_acceso_403_anomalo: {e}")


def registrar_acceso_expedientes_anomalo(request, count: int = 1):
    try:
        ip = obtener_ip_cliente(request)
        user_id = request.user.id if request and request.user.is_authenticated else "anon"
        user_name = request.user.username if request and request.user.is_authenticated else "Anónimo"

        key = f"sec_expedientes_{user_id}_{ip}"
        acumulado = cache.get(key, 0) + count
        cache.set(key, acumulado, timeout=120)

        if acumulado >= 15 and not cache.get(f"sec_exp_alerted_{key}"):
            cache.set(f"sec_exp_alerted_{key}", True, timeout=120)
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_EXPEDIENTES,
                severidad=SEV_WARNING,
                accion="EXFILTRACION_SOSPECHOSA",
                descripcion=f"Acceso o descarga masiva inusual de más de 15 expedientes digitales en menos de 2 minutos por el usuario '{user_name}' ({ip}).",
                detalles={"acumulado": acumulado, "ip": ip}
            )
            crear_notificacion_seguridad(
                "Alerta: Acceso Masivo a Expedientes",
                f"El usuario '{user_name}' desde la IP {ip} ha consultado o descargado más de 15 expedientes digitales en 2 minutos. Verifique la legitimidad de la operación.",
                severidad=SEV_WARNING
            )
    except Exception as e:
        logger.error(f"[SECURITY] Error en registrar_acceso_expedientes_anomalo: {e}")

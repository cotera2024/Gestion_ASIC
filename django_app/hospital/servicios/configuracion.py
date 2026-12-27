from django.http import HttpResponse

from hospital.cache.cifrada import guardar_cifrado, leer_cifrado
from hospital.cache.claves import CACHE_DATOS_DE_PANTALLA_TIMEOUT, CACHE_PLANTEL_VERSION_KEY, CACHE_PREFIX
from hospital.cache.versiones import incrementar_version_cache, obtener_version_cache
from hospital.models import ClientSettings, ConfiguracionPlantel
from hospital.nucleo.cifrado import decrypt_value


_CAMPOS_PLANTEL_TEXTO = (
    "id",
    "nombre_plantel",
    "direccion",
    "municipio",
    "parroquia",
    "estado",
    "rif",
    "director_nombre",
    "director_cargo",
    "director_cedula",
    "talento_nombre",
    "talento_cargo",
    "talento_cedula",
    "pie_texto",
    "sueldo",
)
_CAMPOS_PLANTEL_IMAGEN = (
    "logo_izq",
    "logo_centro",
    "logo_der",
    "sello",
    "foto_plantel",
)


class _ArchivoCacheado:
    __slots__ = ("name", "url")

    def __init__(self, name="", url=""):
        self.name = name or ""
        self.url = url or ""

    def __bool__(self):
        return bool(self.name)

    def __str__(self):
        return self.name


class PlantelCacheado:
    # Copia liviana de ConfiguracionPlantel para leer desde la caché sin tocar la BD
    def __init__(self, datos):
        for campo in _CAMPOS_PLANTEL_TEXTO:
            setattr(self, campo, datos.get(campo))
        self.pk = self.id
        for campo in _CAMPOS_PLANTEL_IMAGEN:
            info = datos.get(campo) or {}
            setattr(self, campo, _ArchivoCacheado(info.get("name", ""), info.get("url", "")))


def _serializar_plantel(plantel):
    if plantel is None:
        return None
    datos = {campo: getattr(plantel, campo) for campo in _CAMPOS_PLANTEL_TEXTO}
    for campo in _CAMPOS_PLANTEL_IMAGEN:
        archivo = getattr(plantel, campo, None)
        nombre = getattr(archivo, "name", "") if archivo else ""
        url = ""
        if nombre:
            try:
                url = archivo.url
            except Exception:
                url = ""
        datos[campo] = {"name": nombre, "url": url}
    return datos


def obtener_configuracion():
    try:
        return ConfiguracionPlantel.objects.first()
    except Exception:
        return None


def plantel_de_pantalla():
    clave = f"{CACHE_PREFIX}_PLANTEL_v{obtener_version_cache(CACHE_PLANTEL_VERSION_KEY)}"
    guardado = leer_cifrado(clave)
    if guardado is None:
        plantel = ConfiguracionPlantel.objects.first()
        datos_plantel = _serializar_plantel(plantel)
        guardado = {"plantel": datos_plantel}
        guardar_cifrado(clave, guardado, timeout=CACHE_DATOS_DE_PANTALLA_TIMEOUT)
        sincronizar_archivo_identidad_plantel(plantel if plantel is not None else False)
        return PlantelCacheado(datos_plantel) if datos_plantel is not None else None
    datos_plantel = guardado.get("plantel")
    return PlantelCacheado(datos_plantel) if datos_plantel is not None else None


def invalidar_plantel():
    incrementar_version_cache(CACHE_PLANTEL_VERSION_KEY)


def datos_identidad_plantel(plantel=None):
    if plantel is None:
        plantel = plantel_de_pantalla()
    obj = plantel if plantel else None
    return {
        "sistema": "ASIC",
        "nombre_plantel": (getattr(obj, "nombre_plantel", "") or "").strip() or "Sistema ASIC",
        "rif": (getattr(obj, "rif", "") or "").strip(),
        "estado": (getattr(obj, "estado", "") or "").strip(),
        "municipio": (getattr(obj, "municipio", "") or "").strip(),
        "parroquia": (getattr(obj, "parroquia", "") or "").strip(),
        "direccion": (getattr(obj, "direccion", "") or "").strip(),
    }


def sincronizar_archivo_identidad_plantel(plantel=None):
    try:
        from pathlib import Path
        from django.conf import settings
        from core_config.scripts.leer_config import escribir_atomico
        from hospital.nucleo.json_rapido import a_json

        ruta = Path(settings.BASE_DIR) / "core_config" / "data" / "plantel_identidad.json"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        datos = datos_identidad_plantel(plantel)
        escribir_atomico(ruta, a_json(datos, indentado=True))
    except Exception:
        pass


def obtener_config_o_error(request=None):
    config = obtener_configuracion()
    if not config or not config.rif:
        from django.template.loader import render_to_string
        context = {"request": request}
        try:
            content = render_to_string("pc/ajustes/configuracion_faltante.html", context, request=request)
            return None, HttpResponse(content, status=200)
        except Exception:
            return None, HttpResponse(
                "<h2 style='color:red; text-align:center;'>La configuración del plantel no ha sido cargada.</h2>"
                "<p style='text-align:center;'>Debe ir al panel de administración y registrar los datos del plantel.</p>",
                status=500
            )
    return config, None


def get_client_config():
    try:
        cfg = ClientSettings.objects.latest("updated_at")
    except ClientSettings.DoesNotExist:
        raise RuntimeError("No hay configuración del cliente guardada.")

    return {
        "api_key": decrypt_value(cfg.api_key_encrypted),
        "endpoint": cfg.endpoint,
        "ia_model": getattr(cfg, "ia_model", "") or "",
        "smtp_email": cfg.smtp_email,
        "smtp_password": decrypt_value(cfg.smtp_password_encrypted) if cfg.smtp_password_encrypted else None,
        "receiving_users": cfg.receiving_users,
    }


def mensaje_servicio_faltante(accion, usuario):
    servicio = "El asistente" if accion == "ia_preguntas" else "El correo"
    if usuario.is_superuser or usuario.groups.filter(name="ADMIN").exists():
        return f"{servicio} aún no está configurado. Complétalo en Ajustes, Configuración del Sistema, Servicios externos."
    return f"{servicio} aún no está configurado. Comunícate con el administrador."


def ia_esta_configurada(cfg=None):
    if cfg is None:
        try:
            cfg = get_client_config()
        except RuntimeError:
            return False
    endpoint = (cfg.get("endpoint") or "").lower()
    return bool(cfg.get("api_key")) or any(local in endpoint for local in ("localhost", "127.0.0.1", ":11434"))

from io import BytesIO
import logging

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile

from hospital.cache.claves import CACHE_DATOS_DE_PANTALLA_TIMEOUT, CACHE_PREFERENCIAS_VERSION_KEY, CACHE_PREFIX
from hospital.cache.versiones import incrementar_version_cache, obtener_version_cache
from hospital.carga_diferida import Diferido
from hospital.models import PreferenciasUsuario
from hospital.validacion_archivos import validar_contenido_archivo

Image = Diferido("PIL.Image")
ImageOps = Diferido("PIL.ImageOps")
pil_features = Diferido("PIL.features")

logger = logging.getLogger(__name__)

TAMANO_MAXIMO_FONDO = 8 * 1024 * 1024
EXTENSIONES_FONDO = (".jpg", ".jpeg", ".png", ".webp", ".avif")
PIXELES_MAXIMOS_FONDO = 40_000_000
LADO_MAXIMO_FONDO = 1920
LADO_MAXIMO_FONDO_MOVIL = 1080

APARIENCIA_POR_DEFECTO = {
    "modo": "claro",
    "paleta": "clasico",
    "distribucion": "clasica",
    "distribucion_movil": "clasica",
    "esquinas": "estandar",
    "escala_texto": "normal",
    "alto_contraste": False,
    "pantalla_inicio": "admin-dashboard",
    "sonido": True,
    "reducir_animaciones": False,
    "fondo_url": "",
    "fondo_movil_url": "",
}


def _clave(usuario_id):
    version = obtener_version_cache(f"{CACHE_PREFERENCIAS_VERSION_KEY}_{usuario_id}")
    return f"{CACHE_PREFIX}_PREFERENCIAS_{usuario_id}_v{version}"


def invalidar_apariencia(usuario_id):
    incrementar_version_cache(f"{CACHE_PREFERENCIAS_VERSION_KEY}_{usuario_id}")


def apariencia_de(usuario):
    try:
        clave = _clave(usuario.pk)
        guardada = cache.get(clave)
        if not isinstance(guardada, dict) or not (APARIENCIA_POR_DEFECTO.keys() <= guardada.keys()):
            preferencias = PreferenciasUsuario.objects.filter(user_id=usuario.pk).first()
            guardada = dict(APARIENCIA_POR_DEFECTO)
            if preferencias:
                guardada.update(
                    modo=preferencias.modo,
                    paleta=preferencias.paleta,
                    distribucion=preferencias.distribucion,
                    distribucion_movil=preferencias.distribucion_movil,
                    esquinas=getattr(preferencias, "esquinas", "estandar") or "estandar",
                    escala_texto=getattr(preferencias, "escala_texto", "normal") or "normal",
                    alto_contraste=bool(getattr(preferencias, "alto_contraste", False)),
                    pantalla_inicio=getattr(preferencias, "pantalla_inicio", "admin-dashboard") or "admin-dashboard",
                    sonido=preferencias.sonido,
                    reducir_animaciones=preferencias.reducir_animaciones,
                    fondo_url=preferencias.fondo.url if preferencias.fondo else "",
                    fondo_movil_url=preferencias.fondo_movil.url if preferencias.fondo_movil else "",
                )
            cache.set(clave, guardada, timeout=CACHE_DATOS_DE_PANTALLA_TIMEOUT)
    except Exception as e:
        logger.warning(f"Apariencia no disponible, se usa la clásica: {e}")
        guardada = dict(APARIENCIA_POR_DEFECTO)
    return _ajustada_al_modo_del_sistema(guardada)


def _ajustada_al_modo_del_sistema(guardada):
    apariencia = dict(APARIENCIA_POR_DEFECTO)
    if isinstance(guardada, dict):
        apariencia.update(guardada)
    if settings.ASIC_OPTIMIZED:
        apariencia.update(fondo_url="", fondo_movil_url="", reducir_animaciones=True, sonido=False)
    apariencia["oscuro"] = apariencia["modo"] == "oscuro"
    apariencia["automatico"] = apariencia["modo"] == "auto"
    apariencia["personalizada"] = (
        apariencia["modo"] != "claro"
        or apariencia["paleta"] != "clasico"
        or apariencia["distribucion"] != "clasica"
        or apariencia["distribucion_movil"] != "clasica"
        or apariencia["esquinas"] != "estandar"
        or apariencia["escala_texto"] != "normal"
        or apariencia["alto_contraste"]
        or apariencia["reducir_animaciones"]
    )
    return apariencia


def pantalla_inicio_de(usuario):
    from hospital.nucleo.grupos import nombres_de_grupos

    if not usuario or not getattr(usuario, "is_authenticated", False):
        return "admin-dashboard"
    destino = apariencia_de(usuario).get("pantalla_inicio") or "admin-dashboard"
    validas = {clave for clave, _ in PreferenciasUsuario.PANTALLAS_INICIO}
    if destino not in validas:
        return "admin-dashboard"
    es_admin = usuario.is_superuser or "ADMIN" in nombres_de_grupos(usuario)
    if destino in PreferenciasUsuario.PANTALLAS_SOLO_ADMIN and not es_admin:
        return "admin-dashboard"
    return destino


def preparar_imagen_de_fondo(archivo, etiqueta="La imagen", es_movil=False):
    if archivo.size > TAMANO_MAXIMO_FONDO:
        raise ValidationError(f"{etiqueta} no debe superar los 8 MB.")
    nombre = (getattr(archivo, "name", "") or "").lower()
    if not nombre.endswith(EXTENSIONES_FONDO):
        raise ValidationError("Formato no admitido. Use JPG, PNG, WEBP o AVIF.")
    validar_contenido_archivo(archivo, etiqueta)
    limite = LADO_MAXIMO_FONDO_MOVIL if es_movil else LADO_MAXIMO_FONDO
    try:
        with Image.open(archivo) as imagen:
            if imagen.width * imagen.height > PIXELES_MAXIMOS_FONDO:
                raise ValidationError(f"{etiqueta} es demasiado grande. Use una de menos de 40 megapíxeles.")
            imagen = ImageOps.exif_transpose(imagen).convert("RGB")
            if imagen.width > limite or imagen.height > limite:
                imagen.thumbnail((limite, limite), Image.Resampling.LANCZOS)
            salida = BytesIO()
            if pil_features.check("avif"):
                imagen.save(salida, "AVIF", quality=62)
                nombre_salida = "fondo.avif"
            elif pil_features.check("webp"):
                imagen.save(salida, "WEBP", quality=80, method=4)
                nombre_salida = "fondo.webp"
            else:
                imagen.save(salida, "JPEG", quality=82, optimize=True)
                nombre_salida = "fondo.jpg"
    except ValidationError:
        raise
    except Exception:
        raise ValidationError(f"{etiqueta} está dañada o no se puede leer.")
    return ContentFile(salida.getvalue(), name=nombre_salida)

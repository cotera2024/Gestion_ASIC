from hospital.cache.cifrada import guardar_cifrado, leer_cifrado
from hospital.cache.claves import CACHE_DATOS_DE_PANTALLA_TIMEOUT, CACHE_NOTIFICACIONES_VERSION_KEY, CACHE_PREFIX
from hospital.cache.versiones import incrementar_version_cache, obtener_version_cache
from hospital.models import Notificacion


def resumen_de_notificaciones():
    clave = f"{CACHE_PREFIX}_NOTIFICACIONES_v{obtener_version_cache(CACHE_NOTIFICACIONES_VERSION_KEY)}"
    resumen = leer_cifrado(clave)
    if resumen is None:
        resumen = (
            Notificacion.objects.filter(leido=False).count(),
            [{
                "id": n.id,
                "titulo": n.titulo or (n.mensaje[:60] + "..."),
                "mensaje": n.mensaje,
                "tipo": n.tipo,
                "fecha": n.fecha_creacion,
            } for n in Notificacion.objects.order_by('-fecha_creacion')[:5]],
        )
        guardar_cifrado(clave, resumen, timeout=CACHE_DATOS_DE_PANTALLA_TIMEOUT)
    return resumen


def invalidar_resumen_de_notificaciones():
    incrementar_version_cache(CACHE_NOTIFICACIONES_VERSION_KEY)

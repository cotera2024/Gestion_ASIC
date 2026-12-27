from django.core.cache import cache


# en lugar de borrar la cache con cache.clear() se sube la version asi no borras todo de un golpe ni todos caen encima a la bd al mismo tiempo y si una peticion vieja termina tarde no pisa datos nuevos
def incrementar_version_cache(clave_version: str):
    try:
        cache.incr(clave_version)
    except Exception:
        val = cache.get(clave_version)
        try:
            val = int(val) + 1 if val is not None else 1
        except (ValueError, TypeError):
            val = 1
        cache.set(clave_version, val, timeout=None)


def obtener_version_cache(clave_version: str) -> int:
    val = cache.get(clave_version)
    if val is None:
        cache.set(clave_version, 1, timeout=None)
        return 1
    try:
        return int(val)
    except (ValueError, TypeError):
        cache.set(clave_version, 1, timeout=None)
        return 1

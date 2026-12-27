import time

from django.core.cache import cache

from hospital.cache.versiones import obtener_version_cache  # noqa: F401


def _verificar_rate_limit_usuario(request, max_por_minuto=15) -> bool:
    u = getattr(request, 'user', None)
    user_key = f"usr_{u.id}" if (u and u.is_authenticated) else f"ip_{request.META.get('REMOTE_ADDR', 'anon')}"
    current_minute = int(time.time() // 60)
    cache_key = f"rate_limit_ia_{user_key}_{current_minute}"
    try:
        total = cache.get(cache_key, 0)
        if total >= max_por_minuto:
            return False
        cache.set(cache_key, total + 1, 65)
        return True
    except Exception:
        return True


def _verificar_permiso_escritura_ia(user) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.groups.filter(name='ADMIN').exists()

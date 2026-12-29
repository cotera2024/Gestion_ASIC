import logging
import uuid

from django.core.cache import cache
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


@require_GET
def estado_salud(request):
    estado_bd = "ok"
    estado_cache = "ok"

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except (DatabaseError, OSError):
        logger.exception("Fallo en chequeo de salud de la base de datos.")
        estado_bd = "error"

    clave_prueba = f"asic_health_{uuid.uuid4().hex}"
    try:
        cache.set(clave_prueba, "ok", timeout=10)
        if cache.get(clave_prueba) != "ok":
            estado_cache = "error"
        cache.delete(clave_prueba)
    except (OSError, ValueError, RuntimeError):
        logger.exception("Fallo en chequeo de salud de la caché.")
        estado_cache = "error"

    saludable = estado_bd == "ok" and estado_cache == "ok"
    return JsonResponse(
        {
            "estado": "ok" if saludable else "degradado",
            "bd": estado_bd,
            "cache": estado_cache,
        },
        status=200 if saludable else 503,
    )

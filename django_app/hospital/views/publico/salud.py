import logging
import sqlite3
import uuid

from django.core.cache import cache
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


@never_cache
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
    except (sqlite3.Error, OSError, ValueError, RuntimeError):
        # DiskCache guarda sus datos en SQLite y sqlite3.Error hereda directo de
        # Exception. En producción es muy raro que el archivo se trabe o se
        # corrompa porque nadie debería borrar ni tocar la carpeta de caché, pero
        # atraparlo aquí evita un 500 si llega a pasar y devuelve 503 limpio.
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

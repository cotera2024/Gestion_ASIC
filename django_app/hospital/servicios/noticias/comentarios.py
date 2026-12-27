import logging

from django.core.cache import cache

from hospital.models import Comentario, Noticia
from hospital.cache.claves import CACHE_COMENTARIOS_PREFIX, CACHE_PREFIX, CACHE_VERSION
from hospital.cache.versiones import incrementar_version_cache, obtener_version_cache
from hospital.nucleo.bitacora_archivo import registrar_log
from hospital.nucleo.json_rapido import JSONDecodeError, a_json, de_json

logger = logging.getLogger(__name__)
TTL_CACHE_COMENTARIOS = 86400


def _key_version_comentarios(noticia_id):
    return f"{CACHE_PREFIX}_COMENTARIOS_VER_{noticia_id}"


def generar_key_comentarios_pagina(noticia_id, page):
    ver = obtener_version_cache(_key_version_comentarios(noticia_id))
    return f"{CACHE_COMENTARIOS_PREFIX}_{noticia_id}_V{ver}_PAGINA_{page}"


def obtener_comentarios_paginados_cache(noticia_id, page=1, por_pagina=10):
    from django.core.paginator import Paginator
    cache_key = generar_key_comentarios_pagina(noticia_id, page)
    data = cache.get(cache_key)

    if data:
        try:
            parsed = de_json(data)
            if parsed.get('version') == CACHE_VERSION and 'comentarios' in parsed:
                return parsed
            else:
                logger.warning(f"Cache de comentarios obsoleto para {cache_key}, regenerando...")
                cache.delete(cache_key)
                data = None
        except (JSONDecodeError, TypeError, ValueError):
            logger.warning(f"Cache corrupto para {cache_key}, regenerando...")
            cache.delete(cache_key)
            data = None

    if data is None:
        logger.info(f"Regenerando caché de comentarios para noticia {noticia_id}, página {page}")
        comentarios_qs = Comentario.objects.filter(noticia_id=noticia_id).prefetch_related('respuestas').order_by('-creado')
        total = comentarios_qs.count()
        logger.info(f"Total en BD: {total}")
        paginator = Paginator(comentarios_qs, por_pagina)
        comentarios_page = paginator.get_page(page)
        logger.info(f"Comentarios en página {page}: {len(comentarios_page.object_list)}")

        comentarios_list = []
        for c in comentarios_page:
            respuestas = []
            for r in c.respuestas.all():
                respuestas.append({
                    "id": r.id,
                    "nombre": r.nombre,
                    "contenido": r.contenido,
                    "archivo_url": r.archivo.url if r.archivo else None,
                    "es_imagen": r.es_imagen,
                    "creado": r.creado.isoformat(),
                })
            comentarios_list.append({
                "id": c.id,
                "nombre": c.nombre,
                "contenido": c.contenido,
                "archivo_url": c.archivo.url if c.archivo else None,
                "es_imagen": c.es_imagen,
                "creado": c.creado.isoformat(),
                "respuestas": respuestas,
            })

        result = {
            "version": CACHE_VERSION,
            "comentarios": comentarios_list,
            "has_next": comentarios_page.has_next(),
            "has_previous": comentarios_page.has_previous(),
            "page": page,
            "total_pages": paginator.num_pages,
            "total_comentarios": total,
        }
        data = a_json(result)
        cache.set(cache_key, data, timeout=TTL_CACHE_COMENTARIOS)
        logger.info(f"Caché guardado para noticia {noticia_id} página {page} con {len(comentarios_list)} comentarios")
        return result

    return de_json(data)


def invalidar_cache_comentarios(noticia_id):
    incrementar_version_cache(_key_version_comentarios(noticia_id))
    logger.info(f"Versión de comentarios para noticia {noticia_id} incrementada (invalidación instantánea)")
    registrar_log(f"COMENTARIOS: Caché invalidada para noticia {noticia_id}")


def precargar_cache_comentarios():
    noticias_recientes = Noticia.objects.filter(activo=True).order_by('-fecha_publicacion')[:5]
    for noticia in noticias_recientes:
        obtener_comentarios_paginados_cache(noticia.id, page=1, por_pagina=10)
    registrar_log("COMENTARIOS: Precarga de página 1 de noticias recientes completada.")

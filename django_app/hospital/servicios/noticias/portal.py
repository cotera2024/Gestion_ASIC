import logging

from django.core.cache import cache
from django.db.models import Count

from hospital.models import Noticia, Reaccion
from hospital.cache.claves import CACHE_IA_VERSION_KEY, CACHE_NOTICIAS_PAGINA_PREFIX, CACHE_NOTICIAS_PRECARGA_PAGES, CACHE_NOTICIAS_VERSION_KEY, CACHE_REACCIONES_NOTICIA_PREFIX, CACHE_VERSION
from hospital.cache.versiones import incrementar_version_cache, obtener_version_cache
from hospital.nucleo.bitacora_archivo import registrar_log
from hospital.nucleo.json_rapido import JSONDecodeError, a_json, de_json

logger = logging.getLogger(__name__)
TTL_CACHE_NOTICIAS = 86400


def generar_key_noticias_pagina(page):
    ver = obtener_version_cache(CACHE_NOTICIAS_VERSION_KEY)
    return f"{CACHE_NOTICIAS_PAGINA_PREFIX}_V{ver}_PAGINA_{page}"


def generar_key_reacciones_noticia(noticia_id):
    return f"{CACHE_REACCIONES_NOTICIA_PREFIX}_{noticia_id}"


def obtener_noticias_paginadas_cache(page=1, session_id=None):
    cache_key = generar_key_noticias_pagina(page)
    data = cache.get(cache_key)

    if data:
        try:
            parsed = de_json(data)
            if parsed.get('version') == CACHE_VERSION and 'noticias' in parsed:
                return parsed
            else:
                logger.warning(f"Cache obsoleto o corrupto para {cache_key} (versión esperada {CACHE_VERSION}), regenerando...")
                cache.delete(cache_key)
                data = None
        except (JSONDecodeError, TypeError, ValueError) as e:
            logger.warning(f"Cache corrupto para {cache_key}: {e}. Regenerando...")
            cache.delete(cache_key)
            data = None

    if data is None:
        logger.info(f"Regenerando caché de noticias para página {page}")
        queryset = Noticia.objects.filter(activo=True).select_related(
            'planilla_asociada'
        ).prefetch_related(
            'imagenes', 'archivos'
        ).annotate(
            total_reacciones_db=Count('reacciones', distinct=True)
        ).order_by('-fecha_publicacion')

        from django.core.paginator import Paginator
        paginator = Paginator(queryset, 20)
        noticias_page = paginator.get_page(page)

        noticias_list = []
        for n in noticias_page:
            imagenes = [{"id": img.id, "imagen": {"url": img.imagen.url}} for img in n.imagenes.all()]
            archivos = [
                {"id": arch.id, "archivo": {"url": arch.archivo.url, "name": arch.archivo.name}}
                for arch in n.archivos.all()
            ]

            json_campos = None
            planilla_data = None
            if n.planilla_asociada:
                planilla_data = {
                    "id": n.planilla_asociada.id,
                    "nombre": n.planilla_asociada.nombre,
                }
                campos_val = n.planilla_asociada.campos
                if isinstance(campos_val, str):
                    json_campos = campos_val
                else:
                    json_campos = a_json(campos_val)

            noticia_data = {
                "id": n.id,
                "titulo": n.titulo,
                "contenido": n.contenido,
                "fecha_publicacion": n.fecha_publicacion.isoformat(),
                "activo": n.activo,
                "planilla_asociada_id": n.planilla_asociada_id,
                "planilla_asociada": planilla_data,
                "json_campos": json_campos,
                "imagenes": imagenes,
                "archivos": archivos,
                "user_reaction": None,
                "total_reacciones": n.total_reacciones_db,
            }
            noticias_list.append(noticia_data)

        result = {
            "version": CACHE_VERSION,
            "noticias": noticias_list,
            "has_next": noticias_page.has_next(),
            "has_previous": noticias_page.has_previous(),
            "page": noticias_page.number,
            "total_pages": paginator.num_pages,
        }
        cache.set(cache_key, a_json(result), timeout=TTL_CACHE_NOTICIAS)
        logger.info(f"Caché de noticias guardado para página {page} con {len(noticias_list)} noticias")
        return result


def obtener_reacciones_noticia_cache(noticia_id):
    cache_key = generar_key_reacciones_noticia(noticia_id)
    data = cache.get(cache_key)

    if data:
        try:
            parsed = de_json(data)
            if parsed.get('version') == CACHE_VERSION:
                return parsed
            else:
                logger.warning(f"Reacciones de noticia {noticia_id} obsoletas, regenerando...")
                cache.delete(cache_key)
                data = None
        except Exception:
            cache.delete(cache_key)
            data = None

    if data is None:
        logger.info(f"Regenerando caché de reacciones para noticia {noticia_id}")
        conteo = Reaccion.objects.filter(noticia_id=noticia_id).values('tipo').annotate(total=Count('tipo'))
        conteo_dict = {item['tipo']: item['total'] for item in conteo}
        result = {"version": CACHE_VERSION, **conteo_dict}
        data = a_json(result)
        cache.set(cache_key, data, timeout=TTL_CACHE_NOTICIAS)
        logger.info(f"Caché de reacciones guardado para noticia {noticia_id}: {conteo_dict}")
        return result

    return de_json(data)


def invalidar_cache_noticias(noticia_id=None, invalidar_ia=True):
    incrementar_version_cache(CACHE_NOTICIAS_VERSION_KEY)
    if invalidar_ia:
        incrementar_version_cache(CACHE_IA_VERSION_KEY)
        logger.info("Versión de páginas de noticias e IA incrementada (invalidación instantánea)")
    else:
        logger.info("Versión de páginas de noticias incrementada (sin afectar caché de IA)")

    if noticia_id:
        cache.delete(generar_key_reacciones_noticia(noticia_id))
        logger.info(f"Detalle y reacciones de noticia {noticia_id} eliminados")

    registrar_log(f"NOTICIAS: Caché invalidada (noticia_id={noticia_id}, ia={invalidar_ia})")


def precargar_cache_noticias():
    logger.info(f"Precargando {CACHE_NOTICIAS_PRECARGA_PAGES} páginas de noticias...")
    for page in range(1, CACHE_NOTICIAS_PRECARGA_PAGES + 1):
        obtener_noticias_paginadas_cache(page=page, session_id=None)
    registrar_log(f"NOTICIAS: Precarga de {CACHE_NOTICIAS_PRECARGA_PAGES} páginas completada.")

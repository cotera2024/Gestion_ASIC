from types import SimpleNamespace
import logging
import os
import tempfile
import zipfile

from django.contrib import messages
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse as render
import dateutil.parser

from hospital.forms.noticias import ComentarioForm, RespuestaForm
from hospital.nucleo.json_rapido import JSONDecodeError, de_json
from hospital.nucleo.reglas import entero_o_none
from hospital.models import Comentario, Noticia, Reaccion, RespuestaPlanilla
from hospital.servicios.seguridad.bitacora import obtener_ip_cliente
from hospital.servicios.noticias.adjuntos import ALLOWED_REACTIONS, NoticiaCacheWrapper
from hospital.servicios.noticias.comentarios import obtener_comentarios_paginados_cache
from hospital.servicios.noticias.portal import obtener_noticias_paginadas_cache, obtener_reacciones_noticia_cache
from hospital.servicios.planillas.respuestas import sanitizar_y_validar_datos_respuesta

logger = logging.getLogger(__name__)


EXTENSIONES_YA_COMPRIMIDAS = {
    ".jpg", ".jpeg", ".png", ".webp", ".avif", ".gif", ".pdf", ".docx", ".xlsx", ".zip", ".gz",
}


def _obtener_noticia_visible(request, noticia_id, con_relaciones=False):
    qs = Noticia.objects
    if con_relaciones:
        qs = qs.select_related("planilla_asociada").prefetch_related("imagenes", "archivos")
    noticia = get_object_or_404(qs, id=noticia_id)
    if not noticia.activo:
        es_admin = request.user.is_authenticated and (
            request.user.is_staff
            or request.user.is_superuser
            or request.user.groups.filter(name="ADMIN").exists()
        )
        if not es_admin:
            raise Http404("La noticia no está disponible.")
    return noticia


def _construir_rango_paginas(actual, total):
    if total <= 7:
        return list(range(1, total + 1))
    paginas = [1]
    inicio = max(2, actual - 1)
    fin = min(total - 1, actual + 1)
    if inicio > 2:
        paginas.append("...")
    paginas.extend(range(inicio, fin + 1))
    if fin < total - 1:
        paginas.append("...")
    paginas.append(total)
    return paginas


def ver_noticias(request):
    from hospital.cache.claves import CACHE_NOTICIAS_VERSION_KEY
    from hospital.cache.etag import aplicar_etag, construir_etag, respuesta_si_no_modificado
    from hospital.cache.versiones import obtener_version_cache

    try:
        page = max(1, int(request.GET.get("page", 1)))
    except ValueError:
        page = 1

    es_hx = bool(request.headers.get("HX-Request"))
    es_anonimo = not request.user.is_authenticated
    etag = None
    if es_anonimo and not es_hx and request.method in ("GET", "HEAD"):
        v_not = obtener_version_cache(CACHE_NOTICIAS_VERSION_KEY)
        ua = getattr(request, "user_agent", None)
        disp = "m" if (ua and getattr(ua, "is_mobile", False)) else "pc"
        etag = construir_etag("not-feed", f"v{v_not}", f"p{page}", disp)
        not_mod = respuesta_si_no_modificado(request, etag, publico=True)
        if not_mod is not None:
            return not_mod

    data = obtener_noticias_paginadas_cache(page=page)
    noticias_wrapped = [NoticiaCacheWrapper(n) for n in data['noticias']]

    class PaginatedNoticias:
        def __init__(self, noticias, data):
            self.object_list = noticias
            self.has_next = data['has_next']
            self.has_previous = data['has_previous']
            self.number = int(data['page'])
            self.paginator = SimpleNamespace(num_pages=int(data['total_pages']))
            self.rango_paginas = _construir_rango_paginas(self.number, self.paginator.num_pages)
        def __iter__(self):
            return iter(self.object_list)
        def __len__(self):
            return len(self.object_list)
        @property
        def next_page_number(self):
            return self.number + 1 if self.has_next else None
        @property
        def previous_page_number(self):
            return self.number - 1 if self.has_previous else None

    noticias_paginadas = PaginatedNoticias(noticias_wrapped, data)

    if es_hx:
        return render(
            request,
            "pc/noticias/tarjeta_noticia.html",
            {"noticias": noticias_paginadas},
        )

    resp = render(request, "pc/noticias/noticias.html", {"noticias": noticias_paginadas})
    if etag:
        aplicar_etag(resp, etag, publico=True)
    return resp


def _procesar_envio(comentario_form, noticia, request, respuesta_form, session_id):
    if request.method == "POST":
        logger.info("Procesando POST en detalle_noticia")
        client_ip = obtener_ip_cliente(request)

        if request.POST.get("website_trap"):
            logger.warning("Spam bot detectado por honeypot en detalle_noticia.")
            messages.error(request, "Petición rechazada por control anti-spam.")
            return (redirect("detalle_noticia", noticia_id=noticia.id)), comentario_form, respuesta_form

        rl_key_sess = f"rate_limit_comment_{session_id}"
        rl_key_ip = f"rate_limit_comment_ip_{client_ip}"

        if request.POST.get('nombre') and request.POST.get('contenido'):
            if cache.get(rl_key_sess) or cache.get(rl_key_ip):
                messages.warning(request, "Por favor espera unos segundos antes de publicar otro comentario.")
                return (redirect("detalle_noticia", noticia_id=noticia.id)), comentario_form, respuesta_form

        if "action_llenar_planilla" in request.POST and noticia.planilla_asociada:
            logger.info("Procesando planilla en noticia")
            is_ajax = (
                request.headers.get("x-requested-with") == "XMLHttpRequest"
                or request.headers.get("HX-Request") == "true"
            )
            rl_encuesta_ip = f"rl_encuesta_{client_ip}_{noticia.planilla_asociada.id}"
            rl_encuesta_sess = f"rl_encuesta_{session_id}_{noticia.planilla_asociada.id}"
            if cache.get(rl_encuesta_ip) or cache.get(rl_encuesta_sess):
                msg = "Ya has enviado una respuesta a esta encuesta recientemente. Espera unos momentos."
                if is_ajax:
                    return JsonResponse({"status": "error", "msg": msg}, status=429), comentario_form, respuesta_form
                messages.warning(request, msg)
                return (redirect("detalle_noticia", noticia_id=noticia.id)), comentario_form, respuesta_form

            try:
                datos_respuestas = {}
                raw_datos = request.POST.get("datos") or request.POST.get("datos_respuestas")
                if raw_datos:
                    try:
                        parsed = de_json(raw_datos)
                        if isinstance(parsed, dict):
                            datos_respuestas = parsed
                        elif isinstance(parsed, list):
                            for campo in parsed:
                                if isinstance(campo, dict):
                                    k = campo.get("name")
                                    v = campo.get("value")
                                    if k:
                                        k_clean = k.replace("[]", "")
                                        if k_clean in datos_respuestas:
                                            if not isinstance(datos_respuestas[k_clean], list):
                                                datos_respuestas[k_clean] = [datos_respuestas[k_clean]]
                                            datos_respuestas[k_clean].append(v)
                                        else:
                                            datos_respuestas[k_clean] = v
                    except (JSONDecodeError, TypeError, ValueError):
                        pass

                if not datos_respuestas:
                    estructura = noticia.planilla_asociada.campos
                    if isinstance(estructura, list):
                        for campo in estructura:
                            if not isinstance(campo, dict):
                                continue
                            nombre_campo = campo.get("name")
                            if not nombre_campo:
                                continue
                            if nombre_campo in request.POST or f"{nombre_campo}[]" in request.POST:
                                if campo.get("type") in ["checkbox-group", "select"] and campo.get("multiple"):
                                    val = request.POST.getlist(nombre_campo) or request.POST.getlist(f"{nombre_campo}[]")
                                else:
                                    val = request.POST.get(nombre_campo) or request.POST.get(f"{nombre_campo}[]")
                                datos_respuestas[nombre_campo] = val

                datos_validados = sanitizar_y_validar_datos_respuesta(noticia.planilla_asociada, datos_respuestas)

                RespuestaPlanilla.objects.create(
                    planilla=noticia.planilla_asociada, datos=datos_validados
                )
                cache.set(rl_encuesta_ip, True, timeout=15)
                cache.set(rl_encuesta_sess, True, timeout=15)

                if is_ajax:
                    return JsonResponse({"status": "ok", "msg": "Enviado correctamente."}), comentario_form, respuesta_form

                messages.success(request, "Enviado correctamente.")
                logger.info("Planilla guardada")
                return (redirect("detalle_noticia", noticia_id=noticia.id)), comentario_form, respuesta_form
            except (ValueError, ValidationError) as e:
                err_msg = e.messages[0] if isinstance(e, ValidationError) and e.messages else str(e)
                logger.warning(f"Error de validación en planilla de noticia {noticia.id}: {err_msg}")
                if is_ajax:
                    return JsonResponse({"status": "error", "msg": err_msg}, status=400), comentario_form, respuesta_form
                messages.error(request, f"Error: {err_msg}")
            except Exception:
                logger.exception(f"Error inesperado al guardar planilla en noticia {noticia.id}")
                msg = "No se pudo guardar la respuesta. Intenta nuevamente."
                if is_ajax:
                    return JsonResponse({"status": "error", "msg": msg}, status=500), comentario_form, respuesta_form
                messages.error(request, msg)

        elif request.POST.get('nombre') and request.POST.get('contenido') and not request.POST.get('comentario_id'):
            logger.info("Procesando nuevo comentario")
            comentario_form = ComentarioForm(request.POST, request.FILES)
            if comentario_form.is_valid():
                comentario = comentario_form.save(commit=False)
                comentario.noticia = noticia
                comentario.save()
                cache.set(rl_key_sess, True, timeout=10)
                cache.set(rl_key_ip, True, timeout=10)
                logger.info(f"Comentario guardado ID: {comentario.id}")
                messages.success(request, "Comentario publicado.")
                return (redirect("detalle_noticia", noticia_id=noticia.id)), comentario_form, respuesta_form
            else:
                logger.warning(f"Formulario de comentario inválido: {comentario_form.errors}")
                for field, errs in comentario_form.errors.items():
                    for err in errs:
                        messages.error(request, f"{err}")

        elif request.POST.get('comentario_id') and request.POST.get('nombre') and request.POST.get('contenido'):
            logger.info("Procesando respuesta")
            respuesta_form = RespuestaForm(request.POST, request.FILES)
            if respuesta_form.is_valid():
                respuesta = respuesta_form.save(commit=False)
                comentario_id = request.POST.get("comentario_id")
                respuesta.comentario = get_object_or_404(
                    Comentario, id=entero_o_none(comentario_id), noticia=noticia
                )
                respuesta.save()
                cache.set(rl_key_sess, True, timeout=10)
                cache.set(rl_key_ip, True, timeout=10)
                logger.info(f"Respuesta guardada ID: {respuesta.id}")
                messages.success(request, "Respuesta publicada.")
                return (redirect("detalle_noticia", noticia_id=noticia.id)), comentario_form, respuesta_form
            else:
                logger.warning(f"Formulario de respuesta inválido: {respuesta_form.errors}")
                for field, errs in respuesta_form.errors.items():
                    for err in errs:
                        messages.error(request, f"{err}")
        else:
            logger.warning("POST sin acción reconocida")
    return None, comentario_form, respuesta_form


def detalle_noticia(request, noticia_id):
    logger.info(f"Acceso a detalle_noticia - ID: {noticia_id} - Método: {request.method}")

    noticia = _obtener_noticia_visible(request, noticia_id, con_relaciones=True)

    if request.method == "POST" and not request.session.session_key:
        request.session.save()
    session_id = request.session.session_key

    try:
        page = int(request.GET.get("page", 1))
    except ValueError:
        page = 1
    por_pagina = 10

    data_comentarios = obtener_comentarios_paginados_cache(
        noticia_id=noticia_id,
        page=page,
        por_pagina=por_pagina
    )

    class RespuestasQuerySet:
        def __init__(self, respuestas):
            self._respuestas = respuestas
        def all(self):
            return self._respuestas
        def exists(self):
            return len(self._respuestas) > 0

    class PaginatedComentarios:
        def __init__(self, data):
            comentarios = []
            for c in data['comentarios']:
                c_obj = SimpleNamespace(**c)
                c_obj.creado = dateutil.parser.isoparse(c['creado'])
                if c.get('archivo_url'):
                    c_obj.archivo = SimpleNamespace(url=c['archivo_url'])
                else:
                    c_obj.archivo = None

                respuestas = []
                for r in c['respuestas']:
                    r_obj = SimpleNamespace(**r)
                    r_obj.creado = dateutil.parser.isoparse(r['creado'])
                    if r.get('archivo_url'):
                        r_obj.archivo = SimpleNamespace(url=r['archivo_url'])
                    else:
                        r_obj.archivo = None
                    respuestas.append(r_obj)
                c_obj.respuestas = RespuestasQuerySet(respuestas)

                comentarios.append(c_obj)

            self.object_list = comentarios
            self.has_next = data['has_next']
            self.has_previous = data['has_previous']
            self.number = int(data['page'])
            self.paginator = SimpleNamespace(
                num_pages=data['total_pages'],
                count=data['total_comentarios']
            )
        def __iter__(self):
            return iter(self.object_list)
        @property
        def next_page_number(self):
            return self.number + 1 if self.has_next else None
        @property
        def previous_page_number(self):
            return self.number - 1 if self.has_previous else None

    page_obj = PaginatedComentarios(data_comentarios)

    if request.headers.get("HX-Request") == "true" and request.GET.get("cargar_comentarios"):
        return render(request, "pc/noticias/lista_comentarios.html", {"comentarios": page_obj})

    comentario_form = ComentarioForm()
    respuesta_form = RespuestaForm()

    respuesta, comentario_form, respuesta_form = _procesar_envio(comentario_form, noticia, request, respuesta_form, session_id)
    if respuesta is not None:
        return respuesta

    context = {
        "noticia": noticia,
        "comentarios": page_obj,
        "comentario_form": comentario_form,
        "respuesta_form": respuesta_form,
    }
    return render(request, "pc/noticias/detalle_noticia.html", context)


def reaccionar_noticia(request, noticia_id):
    if request.method == "POST":
        noticia = _obtener_noticia_visible(request, noticia_id)
        tipo = request.POST.get("tipo")

        if not tipo or tipo not in ALLOWED_REACTIONS:
            return JsonResponse({"status": "error", "msg": "Tipo de reacción no válido."}, status=400)

        if not request.session.session_key:
            request.session.save()
        session_id = request.session.session_key
        client_ip = obtener_ip_cliente(request)

        rl_react_sess = f"rl_react_{session_id}_{noticia_id}"
        rl_react_ip = f"rl_react_ip_{client_ip}_{noticia_id}"
        if cache.get(rl_react_sess) or cache.get(rl_react_ip):
            return JsonResponse({"status": "error", "msg": "Espera un momento."}, status=429)
        cache.set(rl_react_sess, True, timeout=1)
        cache.set(rl_react_ip, True, timeout=1)

        try:
            reaccion_obj, created = Reaccion.objects.get_or_create(
                noticia=noticia,
                session_id=session_id,
                defaults={"tipo": tipo}
            )

            if not created:
                if reaccion_obj.tipo == tipo:
                    reaccion_obj.delete()
                    tipo = "removed"
                else:
                    reaccion_obj.tipo = tipo
                    reaccion_obj.save()
        except Exception:
            logger.exception(f"Error al procesar reacción en noticia {noticia_id}")
            return JsonResponse({"status": "error", "msg": "No se pudo registrar la reacción. Inténtalo de nuevo."}, status=500)

        total = noticia.reacciones.count()
        return JsonResponse({"status": "ok", "tipo": tipo, "total": total})

    return JsonResponse({"status": "error"}, status=405)


def obtener_detalles_reaccion(request, noticia_id):
    from hospital.cache.claves import CACHE_NOTICIAS_VERSION_KEY
    from hospital.cache.etag import construir_etag, respuesta_json_etag
    from hospital.cache.versiones import obtener_version_cache

    _obtener_noticia_visible(request, noticia_id)
    v_not = obtener_version_cache(CACHE_NOTICIAS_VERSION_KEY)
    etag = construir_etag("not-reacc", noticia_id, f"v{v_not}")
    return respuesta_json_etag(request, etag, lambda: obtener_reacciones_noticia_cache(noticia_id), publico=True)


def descargar_contenido(request, noticia_id, tipo_descarga):
    noticia = _obtener_noticia_visible(request, noticia_id)

    temp_zip = tempfile.NamedTemporaryFile(suffix=".zip")
    nombres_vistos = set()

    def obtener_nombre_unico(base):
        nombre_final = base
        contador = 1
        while nombre_final in nombres_vistos:
            nombre, ext = os.path.splitext(base)
            nombre_final = f"{nombre}_{contador}{ext}"
            contador += 1
        nombres_vistos.add(nombre_final)
        return nombre_final

    def _agregar_archivo_zip(zip_file, path):
        if os.path.exists(path):
            arcname = obtener_nombre_unico(os.path.basename(path))
            ext = os.path.splitext(path)[1].lower()
            compresion = zipfile.ZIP_STORED if ext in EXTENSIONES_YA_COMPRIMIDAS else zipfile.ZIP_DEFLATED
            zip_file.write(path, arcname, compress_type=compresion)

    with zipfile.ZipFile(temp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zip_file:
        if tipo_descarga in ["imagenes", "todo"]:
            for img in noticia.imagenes.all():
                _agregar_archivo_zip(zip_file, img.imagen.path)

        if tipo_descarga in ["archivos", "todo"]:
            for doc in noticia.archivos.all():
                _agregar_archivo_zip(zip_file, doc.archivo.path)

        if tipo_descarga == "todo":
            zip_file.writestr(
                "contenido.txt",
                f"{noticia.titulo}\n\n{noticia.contenido}",
                compress_type=zipfile.ZIP_DEFLATED,
            )

    temp_zip.seek(0)
    filename = f"ASIC_{tipo_descarga}_{noticia.id}.zip"
    return FileResponse(temp_zip, as_attachment=True, filename=filename)

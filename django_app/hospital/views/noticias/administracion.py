from types import SimpleNamespace
import logging
import os

import dateutil.parser
from django.contrib import messages
from django.db import transaction
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse as render

from hospital.forms.noticias import ComentarioForm, NoticiaForm, RespuestaForm
from hospital.models import ArchivoNoticia, Comentario, ImagenNoticia, Noticia, PlanillaDinamica, Respuesta
from hospital.servicios.noticias.adjuntos import (
    ALLOWED_DOC_EXTENSIONS,
    ALLOWED_IMG_EXTENSIONS,
    MAX_DOC_SIZE,
    MAX_IMG_SIZE,
    _archivo_noticia_valido,
)
from hospital.servicios.noticias.comentarios import obtener_comentarios_paginados_cache

logger = logging.getLogger(__name__)


def crear_noticia(request, noticia_id=None):
    if noticia_id:
        noticia = get_object_or_404(Noticia, pk=noticia_id)
        es_nueva = False
        titulo_accion = "Editar Noticia"
    else:
        noticia = None
        es_nueva = True
        titulo_accion = "Crear Noticia"

    planillas_disponibles = PlanillaDinamica.objects.filter(en_papelera=False)

    if request.method == "POST":
        form = NoticiaForm(request.POST, instance=noticia)
        imgs = request.FILES.getlist("imagenes")
        archivos_subidos = request.FILES.getlist("archivos")
        errores_archivos = False

        for imagen in imgs:
            ext = os.path.splitext(imagen.name)[1].lower()
            if ext not in ALLOWED_IMG_EXTENSIONS:
                messages.error(request, f"Formato no permitido en imagen '{imagen.name}'. Solo se admiten: {', '.join(sorted(ALLOWED_IMG_EXTENSIONS))}.")
                errores_archivos = True
            elif imagen.size > MAX_IMG_SIZE:
                mb_s = round(imagen.size / (1024 * 1024), 2)
                messages.error(request, f"La imagen '{imagen.name}' supera el límite de 10 MB (tamaño: {mb_s} MB).")
                errores_archivos = True
            elif not _archivo_noticia_valido(request, imagen):
                errores_archivos = True

        for archivo in archivos_subidos:
            ext = os.path.splitext(archivo.name)[1].lower()
            if ext not in ALLOWED_DOC_EXTENSIONS:
                messages.error(request, f"Formato no permitido en documento '{archivo.name}'. Solo se admiten: {', '.join(sorted(ALLOWED_DOC_EXTENSIONS))}.")
                errores_archivos = True
            elif archivo.size > MAX_DOC_SIZE:
                mb_s = round(archivo.size / (1024 * 1024), 2)
                messages.error(request, f"El documento '{archivo.name}' supera el límite de 15 MB (tamaño: {mb_s} MB).")
                errores_archivos = True
            elif not _archivo_noticia_valido(request, archivo):
                errores_archivos = True

        if form.is_valid() and not errores_archivos:
            try:
                with transaction.atomic():
                    noticia = form.save()

                    if imgs:
                        for imagen in imgs:
                            ImagenNoticia.objects.create(noticia=noticia, imagen=imagen)

                    if archivos_subidos:
                        for archivo in archivos_subidos:
                            ArchivoNoticia.objects.create(noticia=noticia, archivo=archivo)

                if es_nueva:
                    messages.success(request, "Noticia publicada exitosamente. ¡Lista para otra!")
                    return redirect("crear_noticia")
                else:
                    messages.success(request, "Cambios guardados correctamente.")
                    return redirect("editar_noticia", noticia_id=noticia.id)

            except Exception:
                logger.exception("Error al guardar noticia y sus adjuntos")
                messages.error(request, "Ocurrió un error al guardar la noticia. Intenta nuevamente.")
        else:
            if not errores_archivos:
                messages.error(request, "Por favor corrige los errores en el formulario.")

    else:
        form = NoticiaForm(instance=noticia)

    return render(
        request,
        "pc/noticias/crear_noticia.html",
        {
            "form": form,
            "noticia": noticia,
            "es_nueva": es_nueva,
            "planillas_disponibles": planillas_disponibles,
            "titulo_accion": titulo_accion,
        },
    )


def eliminar_noticia(request, noticia_id):
    noticia = get_object_or_404(Noticia, pk=noticia_id)
    if request.method == "POST":
        noticia.delete()
        messages.success(request, "Noticia eliminada exitosamente.")
    return redirect("admin_noticias")


def admin_noticias(request):
    from django.core.paginator import Paginator

    noticias_qs = (
        Noticia.objects.prefetch_related("imagenes", "archivos")
        .annotate(total_comentarios=Count("comentarios", distinct=True))
        .order_by("-fecha_publicacion")
    )
    paginator = Paginator(noticias_qs, 20)
    page_obj = paginator.get_page(request.GET.get("page", 1))
    total = paginator.num_pages
    actual = page_obj.number
    if total <= 7:
        rango = list(range(1, total + 1))
    else:
        rango = [1]
        inicio = max(2, actual - 1)
        fin = min(total - 1, actual + 1)
        if inicio > 2:
            rango.append("...")
        rango.extend(range(inicio, fin + 1))
        if fin < total - 1:
            rango.append("...")
        rango.append(total)
    page_obj.rango_paginas = rango
    return render(request, "pc/noticias/administrar_noticias.html", {"noticias": page_obj})


def _construir_pagina_comentarios(data_comentarios):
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
            for c in data["comentarios"]:
                c_obj = SimpleNamespace(**c)
                c_obj.creado = dateutil.parser.isoparse(c["creado"])
                c_obj.archivo = SimpleNamespace(url=c["archivo_url"]) if c.get("archivo_url") else None
                respuestas = []
                for r in c["respuestas"]:
                    r_obj = SimpleNamespace(**r)
                    r_obj.creado = dateutil.parser.isoparse(r["creado"])
                    r_obj.archivo = SimpleNamespace(url=r["archivo_url"]) if r.get("archivo_url") else None
                    respuestas.append(r_obj)
                c_obj.respuestas = RespuestasQuerySet(respuestas)
                comentarios.append(c_obj)

            self.object_list = comentarios
            self.has_next = data["has_next"]
            self.has_previous = data["has_previous"]
            self.number = int(data["page"])
            self.paginator = SimpleNamespace(
                num_pages=data["total_pages"],
                count=data["total_comentarios"],
            )
        def __iter__(self):
            return iter(self.object_list)
        @property
        def next_page_number(self):
            return self.number + 1 if self.has_next else None
        @property
        def previous_page_number(self):
            return self.number - 1 if self.has_previous else None

    return PaginatedComentarios(data_comentarios)


def admin_detalle_noticia(request, noticia_id):
    noticia = get_object_or_404(Noticia.objects.prefetch_related("imagenes", "archivos"), pk=noticia_id)

    try:
        page = int(request.GET.get("page", 1))
    except ValueError:
        page = 1

    data_comentarios = obtener_comentarios_paginados_cache(noticia_id=noticia.id, page=page, por_pagina=10)
    page_obj = _construir_pagina_comentarios(data_comentarios)

    if request.headers.get("HX-Request") == "true" and request.GET.get("cargar_comentarios"):
        return render(
            request,
            "pc/noticias/lista_comentarios.html",
            {"comentarios": page_obj, "en_admin_noticias": True, "noticia_id_actual": noticia.id},
        )

    comentario_form = ComentarioForm()
    respuesta_form = RespuestaForm()

    if request.method == "POST":
        if request.POST.get("comentario_id") and request.POST.get("nombre") and request.POST.get("contenido"):
            respuesta_form = RespuestaForm(request.POST, request.FILES)
            if respuesta_form.is_valid():
                comentario_padre = get_object_or_404(Comentario, id=request.POST.get("comentario_id"), noticia=noticia)
                resp_obj = respuesta_form.save(commit=False)
                resp_obj.comentario = comentario_padre
                resp_obj.save()
                messages.success(request, "Respuesta publicada.")
                return redirect("admin_detalle_noticia", noticia_id=noticia.id)
            for _, errs in respuesta_form.errors.items():
                for err in errs:
                    messages.error(request, str(err))
        elif request.POST.get("nombre") and request.POST.get("contenido"):
            comentario_form = ComentarioForm(request.POST, request.FILES)
            if comentario_form.is_valid():
                com_obj = comentario_form.save(commit=False)
                com_obj.noticia = noticia
                com_obj.save()
                messages.success(request, "Comentario publicado.")
                return redirect("admin_detalle_noticia", noticia_id=noticia.id)
            for _, errs in comentario_form.errors.items():
                for err in errs:
                    messages.error(request, str(err))

    nombre_admin = (request.user.get_full_name() or request.user.first_name or request.user.username or "Administrador").strip()
    return render(
        request,
        "pc/noticias/admin_detalle_noticia.html",
        {
            "noticia": noticia,
            "comentarios": page_obj,
            "comentario_form": comentario_form,
            "respuesta_form": respuesta_form,
            "en_admin_noticias": True,
            "noticia_id_actual": noticia.id,
            "nombre_admin": nombre_admin,
        },
    )


def _es_origen_admin(request):
    if request.POST.get("origen") == "admin":
        return True
    referer = request.META.get("HTTP_REFERER") or ""
    return "/noticias/admin/" in referer


def eliminar_comentario(request, comentario_id):
    comentario = get_object_or_404(Comentario, id=comentario_id)
    noticia_id = comentario.noticia_id
    if request.method == "POST":
        comentario.delete()
        if request.headers.get("HX-Request") or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"status": "ok", "msg": "Comentario eliminado."})
        messages.success(request, "Comentario eliminado correctamente.")
    destino = "admin_detalle_noticia" if _es_origen_admin(request) else "detalle_noticia"
    return redirect(destino, noticia_id=noticia_id)


def eliminar_respuesta(request, respuesta_id):
    respuesta = get_object_or_404(Respuesta, id=respuesta_id)
    noticia_id = respuesta.comentario.noticia_id
    if request.method == "POST":
        respuesta.delete()
        if request.headers.get("HX-Request") or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"status": "ok", "msg": "Respuesta eliminada."})
        messages.success(request, "Respuesta eliminada correctamente.")
    destino = "admin_detalle_noticia" if _es_origen_admin(request) else "detalle_noticia"
    return redirect(destino, noticia_id=noticia_id)


def eliminar_adjunto_noticia(request, tipo, adjunto_id):
    if tipo == "imagen":
        adjunto = get_object_or_404(ImagenNoticia, id=adjunto_id)
    elif tipo == "archivo":
        adjunto = get_object_or_404(ArchivoNoticia, id=adjunto_id)
    else:
        return JsonResponse({"status": "error", "msg": "Tipo de adjunto no válido"}, status=400)

    noticia_id = adjunto.noticia_id
    if request.method == "POST":
        adjunto.delete()
        if request.headers.get("HX-Request") or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"status": "ok", "msg": "Adjunto eliminado."})
        messages.success(request, "Elemento adjunto eliminado correctamente.")
    return redirect("editar_noticia", noticia_id=noticia_id)

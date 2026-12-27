import os

from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse as render

from hospital.servicios.expedientes.datos import titulos_por_categoria
from hospital.servicios.seguridad.bloqueos import registrar_acceso_expedientes_anomalo
from hospital.models import CargaFamiliar, ConfiguracionPlantel, DatosBancarios, Expediente, Trabajador
from hospital.servicios.expedientes.catalogo import (
    MAPA_SUBFORMULARIOS,
    METADATA_CATEGORIAS_EXPEDIENTE,
    MODELOS_DETALLE,
    obtener_campos_visibles,
    obtener_icono_metadata,
)


def _correo_del_expediente(archivos_documentos, archivos_imagenes, categoria_secundaria, exp, identificador_clave, metadatos_limpios, request, titulo_principal, trabajador):
    lineas_correo = [
        "EXPEDIENTE DIGITAL - SISTEMA ASIC / CDI",
        "==================================================",
        f"DOCUMENTO:       {titulo_principal}",
        f"CATEGORÍA:       {categoria_secundaria}",
    ]
    if identificador_clave:
        lineas_correo.append(f"IDENTIFICADOR:   {identificador_clave}")
    lineas_correo.extend([
        f"FECHA REGISTRO:  {exp.fecha_subida.strftime('%d/%m/%Y %I:%M %p')}",
        "",
        "DATOS DEL TRABAJADOR:",
        f"- Nombres y Apellidos: {trabajador.nombres} {trabajador.apellidos}",
        f"- Cédula de Identidad: {trabajador.cedula}",
        f"- Cargo: {trabajador.cargo or 'No especificado'}",
        f"- Dependencia: {trabajador.dependencia or 'No especificada'}",
        f"- Estatus: {trabajador.estatus.title() if trabajador.estatus else 'N/A'}",
        "",
        "ESPECIFICACIONES DEL DOCUMENTO:",
    ])
    for m in metadatos_limpios:
        lineas_correo.append(f"- {m['label']}: {m['valor']}")
    if exp.anotacion:
        lineas_correo.append(f"- Observaciones: {exp.anotacion}")

    archivos_para_correo = archivos_imagenes + archivos_documentos
    if archivos_para_correo:
        lineas_correo.append("")
        lineas_correo.append(f"SOPORTES INCLUIDOS EN LA FICHA PDF ADJUNTA ({len(archivos_para_correo)}):")
        for a in archivos_para_correo:
            tipo_tag = "Imagen" if a.get("es_imagen") else "Documento"
            lineas_correo.append(f"- [{tipo_tag}] {a['label']}")

    lineas_correo.extend([
        "",
        "Se adjunta la Ficha Formal en formato PDF con los datos y soportes digitalizados.",
        "---",
        "Notificación oficial emitida desde el Sistema Integral Hospitalario ASIC / CDI.",
    ])

    asunto_correo = f"[Expediente ASIC] {titulo_principal} - {trabajador.nombres} {trabajador.apellidos} (C.I. {trabajador.cedula})"
    cuerpo_correo = "\n".join(lineas_correo)
    return asunto_correo, cuerpo_correo


def _tarjeta_expediente(custom_groups, data_agrupada, exp, request, todos_los_items, total_archivos_general, total_expedientes, trabajador):
    cat = exp.categoria
    detalle = None
    relaciones = [
        "identidad",
        "carnet_patria",
        "militar",
        "residencia",
        "banco",
        "legal_profesional",
        "administrativo",
        "seguridad_social",
        "salud",
        "bioseguridad",
        "declaracion_patrimonio",
        "dotacion_social",
        "personalizado",
    ]
    for r in relaciones:
        if hasattr(exp, r):
            detalle = getattr(exp, r)
            break
    if not detalle:
        for rel_m2m in ("academica", "capacitacion", "experiencia", "cargas_familiares"):
            items_rel = list(getattr(exp, rel_m2m).all())
            if items_rel:
                detalle = items_rel[0]
                break

    datos_tabla = []
    if detalle:
        if hasattr(detalle, 'datos_visibles') and callable(detalle.datos_visibles):
            datos_tabla = detalle.datos_visibles()
        else:
            campos_raw = obtener_campos_visibles(detalle)
            for field in campos_raw:
                if field.name in ["especificar_banco", "especificar_parentesco"]:
                    continue
                valor_real = getattr(detalle, field.name)
                if field.name == "banco":
                    if valor_real == "otro":
                        valor_real = getattr(detalle, "especificar_banco", "Otro")
                    else:
                        display_val = dict(
                            DatosBancarios._meta.get_field("banco").choices
                        ).get(valor_real, valor_real)
                        valor_real = display_val
                if field.name == "parentesco":
                    if valor_real == "otro":
                        valor_real = getattr(detalle, "especificar_parentesco", "Otro")
                    else:
                        display_val = dict(
                            CargaFamiliar._meta.get_field("parentesco").choices
                        ).get(valor_real, valor_real)
                        valor_real = display_val
                if isinstance(valor_real, bool):
                    valor_real = "Sí" if valor_real else "No"
                if valor_real is not None and valor_real != "":
                    datos_tabla.append(
                        {"label": field.verbose_name, "valor": valor_real}
                    )

    cat_meta = METADATA_CATEGORIAS_EXPEDIENTE.get(cat, {
        "icono": "fas fa-folder",
        "color_tema": "#4e73df",
        "color_gradiente": "linear-gradient(135deg, #2e59d9 0%, #4e73df 100%)",
        "color_bg": "rgba(78, 115, 223, 0.12)",
        "color_sombra": "rgba(78, 115, 223, 0.35)",
        "nombre_defecto": dict(Expediente.CATEGORIAS_CHOICES).get(cat, cat),
        "campo_subtitulo": [],
    })

    metadatos_limpios = []
    archivos_imagenes = []
    archivos_documentos = []

    archivos_oficiales = []
    for d in datos_tabla:
        lbl = d.get("label", "")
        val = d.get("valor")
        if hasattr(val, "url") or hasattr(val, "file") or (isinstance(val, str) and (val.startswith("/media/") or val.startswith("http"))):
            url = getattr(val, "url", str(val))
            name = getattr(val, "name", os.path.basename(url))
            ext = os.path.splitext(name)[1].lower()
            doc_obj = {
                "url": url,
                "nombre": os.path.basename(name),
                "label": lbl or "Documento Oficial",
                "es_oficial": True,
                "es_adicional": False,
                "tipo_badge": "Documento Oficial",
                "badge_class": "badge-primary",
            }
            if ext in [".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"]:
                doc_obj["es_imagen"] = True
                archivos_imagenes.append(doc_obj)
            else:
                doc_obj["es_pdf"] = (ext == ".pdf")
                doc_obj["ext"] = ext.replace(".", "").upper() or "DOC"
                archivos_documentos.append(doc_obj)
            archivos_oficiales.append(doc_obj)
        else:
            if val is not None and str(val).strip() != "":
                metadatos_limpios.append({
                    "label": lbl,
                    "valor": val,
                    "icono": obtener_icono_metadata(lbl)
                })

    for arch in exp.archivos_adicionales.all():
        if arch.archivo:
            try:
                url = arch.archivo.url
            except Exception:
                continue
            name = arch.nombre_original or os.path.basename(arch.archivo.name)
            mime = (arch.tipo_mime or "").lower()
            ext = os.path.splitext(name)[1].lower()
            doc_obj = {
                "id": arch.id,
                "url": url,
                "nombre": name,
                "label": arch.nombre_original or "Soporte Extra",
                "es_oficial": False,
                "es_adicional": True,
                "tipo_badge": "Soporte Extra",
                "badge_class": "badge-warning text-dark",
                "puede_renombrar": True,
            }
            if "image" in mime or ext in [".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".svg"]:
                doc_obj["es_imagen"] = True
                archivos_imagenes.append(doc_obj)
            else:
                doc_obj["es_pdf"] = ("pdf" in mime or ext == ".pdf")
                doc_obj["ext"] = ext.replace(".", "").upper() or "DOC"
                archivos_documentos.append(doc_obj)

    total_archivos = len(archivos_imagenes) + len(archivos_documentos)
    total_archivos_general += total_archivos
    total_expedientes += 1

    meta_dict = {m["label"].strip().lower(): str(m["valor"]).strip() for m in metadatos_limpios}
    subtitulo_display = ""
    identificador_clave = ""
    nombre_cat_display = dict(Expediente.CATEGORIAS_CHOICES).get(cat, cat)
    categoria_secundaria = nombre_cat_display
    titulo_principal = nombre_cat_display

    categoria_secundaria, identificador_clave, subtitulo_display, titulo_principal = titulos_por_categoria(cat, categoria_secundaria, datos_tabla, detalle, identificador_clave, meta_dict, metadatos_limpios, subtitulo_display, titulo_principal, trabajador)

    tiene_nota = bool(exp.anotacion and exp.anotacion.strip() and exp.anotacion.strip() not in ["-", "Sin anotación"])

    form_edicion = None
    if cat in MAPA_SUBFORMULARIOS:
        form_cls = MAPA_SUBFORMULARIOS[cat]
        det_inst = detalle
        if not det_inst and cat in MODELOS_DETALLE:
            det_inst = MODELOS_DETALLE[cat](expediente=exp)
        if det_inst:
            try:
                form_edicion = form_cls(instance=det_inst, prefix=f"edit_exp_{exp.id}")
            except Exception:
                form_edicion = None

    asunto_correo, cuerpo_correo = _correo_del_expediente(archivos_documentos, archivos_imagenes, categoria_secundaria, exp, identificador_clave, metadatos_limpios, request, titulo_principal, trabajador)

    item = {
        "expediente": exp,
        "detalle": detalle,
        "form_edicion": form_edicion,
        "datos_tabla": datos_tabla,
        "metadatos_limpios": metadatos_limpios,
        "archivos_imagenes": archivos_imagenes,
        "archivos_documentos": archivos_documentos,
        "total_archivos": total_archivos,
        "total_imagenes": len(archivos_imagenes),
        "archivos_extras": exp.archivos_adicionales.all(),
        "icono": cat_meta["icono"],
        "color_tema": cat_meta["color_tema"],
        "color_gradiente": cat_meta["color_gradiente"],
        "color_bg": cat_meta["color_bg"],
        "color_sombra": cat_meta["color_sombra"],
        "titulo_principal": titulo_principal,
        "categoria_secundaria": categoria_secundaria,
        "categoria_display": categoria_secundaria,
        "subtitulo_display": subtitulo_display,
        "identificador_clave": identificador_clave,
        "tiene_nota": tiene_nota,
        "asunto_correo": asunto_correo,
        "cuerpo_correo": cuerpo_correo,
        "tipo_url": cat,
    }

    todos_los_items.append(item)

    if cat == "categoria_personalizada":
        custom_groups.append(
            {
                "grouper": f"custom_{exp.id}",
                "nombre_display": nombre_cat_display,
                "icono": cat_meta["icono"],
                "items": [item],
                "tipo_url": cat,
            }
        )
    elif cat in data_agrupada:
        data_agrupada[cat].append(item)
    return total_archivos_general, total_expedientes


def ver_expediente_trabajador(request, trabajador_id):
    trabajador = get_object_or_404(Trabajador, pk=trabajador_id)
    registrar_acceso_expedientes_anomalo(request)
    qs_expedientes = (
        Expediente.objects.filter(trabajador=trabajador)
        .select_related(
            "identidad",
            "carnet_patria",
            "militar",
            "residencia",
            "banco",
            "legal_profesional",
            "administrativo",
            "seguridad_social",
            "salud",
            "bioseguridad",
            "declaracion_patrimonio",
            "dotacion_social",
            "personalizado",
        )
        .prefetch_related(
            "archivos_adicionales",
            "academica",
            "capacitacion",
            "experiencia",
            "cargas_familiares",
        )
        .order_by("-fecha_subida")
    )
    grupos_visuales = []
    orden_categorias = [
        "documentos_identidad",
        "carnet_patria",
        "situacion_militar",
        "residencia",
        "datos_bancarios",
        "info_academica",
        "estatus_legal",
        "capacitacion",
        "experiencia",
        "datos_administrativos",
        "seguridad_social",
        "salud_perfil",
        "bioseguridad",
        "declaracion_patrimonio",
        "carga_familiar",
        "social_uniforme",
    ]
    data_agrupada = {k: [] for k in orden_categorias}
    custom_groups = []

    total_expedientes = 0
    total_archivos_general = 0
    todos_los_items = []

    for exp in qs_expedientes:
        total_archivos_general, total_expedientes = _tarjeta_expediente(custom_groups, data_agrupada, exp, request, todos_los_items, total_archivos_general, total_expedientes, trabajador)

    for cat in orden_categorias:
        if data_agrupada[cat]:
            c_meta = METADATA_CATEGORIAS_EXPEDIENTE.get(cat, {"icono": "fas fa-folder"})
            grupos_visuales.append(
                {
                    "grouper": cat,
                    "nombre_display": dict(Expediente.CATEGORIAS_CHOICES).get(cat, cat),
                    "icono": c_meta.get("icono", "fas fa-folder"),
                    "items": data_agrupada[cat],
                    "tipo_url": cat,
                }
            )
    grupos_visuales.extend(custom_groups)

    expediente_abrir = request.session.pop("asic_expediente_abrir", None)
    expediente_modo_edicion = request.session.pop("asic_expediente_modo_edicion", None)
    plantel = ConfiguracionPlantel.objects.first()

    return render(
        request,
        "pc/expedientes/ver_expediente.html",
        {
            "trabajador": trabajador,
            "plantel": plantel,
            "grupos_expedientes": grupos_visuales,
            "todos_los_items": todos_los_items,
            "total_expedientes": total_expedientes,
            "total_archivos_general": total_archivos_general,
            "total_categorias": len(grupos_visuales),
            "expediente_abrir": expediente_abrir,
            "expediente_modo_edicion": expediente_modo_edicion,
        },
    )

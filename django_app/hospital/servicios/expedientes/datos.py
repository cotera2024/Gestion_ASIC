import os

from hospital.models import CargaFamiliar, DatosBancarios, Expediente
from hospital.servicios.expedientes.catalogo import (
    METADATA_CATEGORIAS_EXPEDIENTE,
    obtener_campos_visibles,
    obtener_icono_metadata,
)


def titulos_por_categoria(cat, categoria_secundaria, datos_tabla, detalle, identificador_clave, meta_dict, metadatos_limpios, subtitulo_display, titulo_principal, trabajador):
    if cat == "documentos_identidad":
        tipo_doc = meta_dict.get("tipo de documento") or (detalle.get_tipo_documento_display() if hasattr(detalle, 'get_tipo_documento_display') else "Cédula de Identidad")
        num_doc = meta_dict.get("número de documento", "")
        if (not num_doc or num_doc == "No especificado") and trabajador and trabajador.cedula:
            num_doc = trabajador.cedula
        titulo_principal = tipo_doc
        categoria_secundaria = "Documentos de Identidad"
        if num_doc:
            identificador_clave = f"Nº {num_doc}"
        f_venc = meta_dict.get("fecha de vencimiento", "")
        subtitulo_display = f"Vence: {f_venc}" if (f_venc and f_venc != "No especificada") else "Documento de Identificación"

    elif cat == "carnet_patria":
        cod = meta_dict.get("código", meta_dict.get("codigo", ""))
        serial = meta_dict.get("serial", "")
        titulo_principal = "Carnet de la Patria"
        categoria_secundaria = "Carnet de la Patria"
        if serial and serial != "No especificado":
            identificador_clave = f"Serial: {serial}"
        elif cod and cod != "No especificado":
            identificador_clave = f"Código: {cod}"
        if cod and cod != "No especificado":
            subtitulo_display = f"Código: {cod}"
        else:
            subtitulo_display = "Plataforma Patria"

    elif cat == "situacion_militar":
        num = meta_dict.get("número de inscripción", meta_dict.get("numero de inscripcion", ""))
        circ = meta_dict.get("circunscripción", meta_dict.get("circunscripcion", ""))
        titulo_principal = "Situación Militar"
        categoria_secundaria = "Situación Militar"
        if num and num != "No especificado":
            identificador_clave = f"Nº {num}"
        if circ and circ != "No especificada":
            subtitulo_display = f"Circunscripción: {circ}"
        else:
            subtitulo_display = "Registro Militar"

    elif cat == "residencia":
        mun = meta_dict.get("municipio", "")
        est = meta_dict.get("estado", "")
        parr = meta_dict.get("parroquia", "")
        titulo_principal = "Constancia de Residencia"
        categoria_secundaria = "Residencia y Domicilio"
        if mun and est:
            identificador_clave = f"{mun}, {est}"
        elif mun or est or parr:
            identificador_clave = mun or est or parr
        dir_val = meta_dict.get("dirección", meta_dict.get("direccion", ""))
        subtitulo_display = dir_val if dir_val else "Domicilio Registrado"

    elif cat == "datos_bancarios":
        banco = meta_dict.get("banco", "Entidad Bancaria")
        tipo_cta = meta_dict.get("tipo de cuenta", "")
        num_cta = meta_dict.get("número de cuenta", meta_dict.get("numero de cuenta", ""))
        titulo_principal = banco
        categoria_secundaria = "Datos Bancarios"
        if tipo_cta:
            identificador_clave = f"Cuenta {tipo_cta}"
        if num_cta and len(num_cta) >= 4:
            subtitulo_display = f"Nº ...{num_cta[-4:]}"
        else:
            subtitulo_display = num_cta or "Cuenta para Nómina"

    elif cat == "info_academica":
        titulo = meta_dict.get("título obtenido", meta_dict.get("titulo obtenido", ""))
        nivel = meta_dict.get("nivel educativo", "")
        inst = meta_dict.get("institución", meta_dict.get("institucion", ""))
        titulo_principal = titulo if titulo else (f"Nivel: {nivel}" if nivel else "Formación Académica")
        categoria_secundaria = "Información Académica"
        if inst:
            identificador_clave = inst
        elif nivel:
            identificador_clave = nivel
        f_grad = meta_dict.get("fecha de graduación", meta_dict.get("fecha de graduacion", ""))
        subtitulo_display = f"Graduado: {f_grad}" if f_grad else (inst or "Estudios Culminados")

    elif cat == "estatus_legal":
        col = meta_dict.get("colegio profesional", "")
        mpps = meta_dict.get("matrícula mpps", meta_dict.get("matricula mpps", ""))
        nro_col = meta_dict.get("número de colegiado", meta_dict.get("numero de colegiado", ""))
        titulo_principal = col if col else "Estatus Legal y Colegiatura"
        categoria_secundaria = "Estatus Legal y Colegiatura"
        if mpps:
            identificador_clave = f"MPPS: {mpps}"
        elif nro_col:
            identificador_clave = f"Col: {nro_col}"
        subtitulo_display = f"Colegiado Nº {nro_col}" if (col and nro_col) else "Habilitación Profesional"

    elif cat == "capacitacion":
        curso = meta_dict.get("curso o taller", meta_dict.get("curso", meta_dict.get("título", "")))
        horas = meta_dict.get("horas académicas", meta_dict.get("horas academicas", ""))
        inst = meta_dict.get("institución", meta_dict.get("institucion", ""))
        titulo_principal = curso if curso else "Curso / Capacitación"
        categoria_secundaria = "Capacitación y Cursos"
        if horas:
            identificador_clave = f"{horas} Horas"
        subtitulo_display = inst or "Capacitación Aprobada"

    elif cat == "experiencia":
        cargo = meta_dict.get("cargo", meta_dict.get("puesto", ""))
        empresa = meta_dict.get("empresa o institución", meta_dict.get("empresa", meta_dict.get("institución", "")))
        titulo_principal = cargo if cargo else (empresa or "Experiencia Laboral")
        categoria_secundaria = "Experiencia Laboral"
        if cargo and empresa:
            identificador_clave = empresa
        f_ini = meta_dict.get("fecha de inicio", "")
        f_fin = meta_dict.get("fecha de fin", "Actual")
        subtitulo_display = f"{f_ini} - {f_fin}" if f_ini else "Trayectoria Laboral"

    elif cat == "datos_administrativos":
        cargo_adm = meta_dict.get("cargo nominal", meta_dict.get("cargo", ""))
        depto = meta_dict.get("departamento o servicio", meta_dict.get("departamento", ""))
        est_lab = meta_dict.get("estatus laboral", "")
        titulo_principal = cargo_adm if cargo_adm else "Datos Administrativos"
        categoria_secundaria = "Datos Administrativos"
        identificador_clave = est_lab or depto or ""
        f_ing = meta_dict.get("fecha de ingreso", "")
        subtitulo_display = f"Ingreso: {f_ing}" if f_ing else (depto or "Ficha Administrativa")

    elif cat == "seguridad_social":
        ivss = meta_dict.get("número de afiliación ivss", meta_dict.get("numero de afiliacion ivss", meta_dict.get("afiliación ivss", "")))
        patronal = meta_dict.get("número patronal", meta_dict.get("numero patronal", ""))
        titulo_principal = "Seguridad Social (IVSS)"
        categoria_secundaria = "Seguridad Social"
        if ivss:
            identificador_clave = f"IVSS: {ivss}"
        elif patronal:
            identificador_clave = f"Patronal: {patronal}"
        cotiz = meta_dict.get("semanas cotizadas", "")
        subtitulo_display = f"Cotizaciones: {cotiz}" if cotiz else "Afiliación IVSS"

    elif cat == "salud_perfil":
        sangre = meta_dict.get("tipo de sangre", "")
        alergias = meta_dict.get("alergias conocidas", "")
        titulo_principal = "Perfil de Salud y Vacunación"
        categoria_secundaria = "Salud y Vacunación"
        if sangre:
            identificador_clave = f"Sangre: {sangre}"
        subtitulo_display = f"Alergias: {alergias}" if alergias else "Ficha Médica Ocupacional"

    elif cat == "bioseguridad":
        tipo = meta_dict.get("tipo de requisito", "")
        nro = meta_dict.get("nº de registro / certificado", "")
        inst = meta_dict.get("institución emisora", "")
        titulo_principal = tipo if tipo else "Requisito de Bioseguridad"
        categoria_secundaria = "Bioseguridad y Salud"
        if nro:
            identificador_clave = f"Reg: {nro}"
        elif inst:
            identificador_clave = inst
        venc = meta_dict.get("fecha de vencimiento", "")
        subtitulo_display = f"Vence: {venc}" if venc else (inst or "Certificación Sanitaria")

    elif cat == "declaracion_patrimonio":
        tipo = meta_dict.get("tipo de declaración", "")
        cert = meta_dict.get("nº certificado / comprobante cgr", "")
        ejer = meta_dict.get("ejercicio fiscal", "")
        titulo_principal = f"DJP ({tipo})" if tipo else "Declaración Jurada CGR"
        categoria_secundaria = "Contraloría (CGR)"
        if cert:
            identificador_clave = f"CGR: {cert}"
        elif ejer:
            identificador_clave = f"Fiscal: {ejer}"
        subtitulo_display = f"Ejercicio Fiscal: {ejer}" if ejer else "Comprobante de Transmisión CGR"

    elif cat == "carga_familiar":
        parentesco = meta_dict.get("parentesco", "Familiar")
        nombres = meta_dict.get("nombres y apellidos", meta_dict.get("nombre", meta_dict.get("nombres", "")))
        cedula_fam = meta_dict.get("cédula de identidad", meta_dict.get("cedula", ""))
        titulo_principal = nombres if nombres else f"Familiar ({parentesco})"
        categoria_secundaria = "Carga Familiar"
        identificador_clave = f"Parentesco: {parentesco}"
        subtitulo_display = f"Cédula: {cedula_fam}" if cedula_fam else f"Vínculo: {parentesco}"

    elif cat == "social_uniforme":
        camisa = meta_dict.get("talla de camisa", "")
        pantalon = meta_dict.get("talla de pantalón", meta_dict.get("talla de pantalon", ""))
        zapato = meta_dict.get("talla de calzado", meta_dict.get("talla de zapatos", ""))
        titulo_principal = "Dotación de Uniforme"
        categoria_secundaria = "Dotación y Beneficios"
        if camisa or pantalon:
            identificador_clave = f"Talla: {camisa}/{pantalon}"
        elif zapato:
            identificador_clave = f"Calzado: {zapato}"
        f_ent = meta_dict.get("fecha de entrega", "")
        subtitulo_display = f"Entrega: {f_ent}" if f_ent else "Equipamiento Asignado"

    elif cat == "categoria_personalizada":
        titulo_personalizado = "Documento Personalizado"
        if detalle and hasattr(detalle, 'datos_visibles'):
            for d in datos_tabla:
                if d['label'] == 'Nombre del Documento/Categoría':
                    titulo_personalizado = d['valor']
                    break
        elif detalle and hasattr(detalle, 'nombre_categoria'):
            titulo_personalizado = getattr(detalle, "nombre_categoria", "Documento Personalizado")
        titulo_principal = titulo_personalizado
        categoria_secundaria = "Documento Adicional"
        subtitulo_display = meta_dict.get("descripción", meta_dict.get("descripcion", "Documento adicional"))

    else:
        cat_meta = METADATA_CATEGORIAS_EXPEDIENTE.get(cat, {})
        for campo in cat_meta.get("campo_subtitulo", []):
            cl = campo.strip().lower()
            if cl in meta_dict and meta_dict[cl]:
                subtitulo_display = f"{campo}: {meta_dict[cl]}"
                break
        if not subtitulo_display and metadatos_limpios:
            subtitulo_display = f"{metadatos_limpios[0]['label']}: {metadatos_limpios[0]['valor']}"
        if not subtitulo_display:
            subtitulo_display = "Registro digitalizado"
    return categoria_secundaria, identificador_clave, subtitulo_display, titulo_principal


def _extraer_datos_unificados(exp, trabajador=None):
    if not trabajador:
        trabajador = exp.trabajador
    cat = exp.categoria
    detalle = None
    relaciones = [
        "identidad", "carnet_patria", "militar", "residencia", "banco",
        "legal_profesional", "administrativo", "seguridad_social", "salud",
        "bioseguridad", "declaracion_patrimonio",
        "dotacion_social", "personalizado",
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
                        valor_real = dict(DatosBancarios._meta.get_field("banco").choices).get(valor_real, valor_real)
                if field.name == "parentesco":
                    if valor_real == "otro":
                        valor_real = getattr(detalle, "especificar_parentesco", "Otro")
                    else:
                        valor_real = dict(CargaFamiliar._meta.get_field("parentesco").choices).get(valor_real, valor_real)
                if isinstance(valor_real, bool):
                    valor_real = "Sí" if valor_real else "No"
                if valor_real is not None and valor_real != "":
                    datos_tabla.append({"label": field.verbose_name, "valor": valor_real})

    metadatos_limpios = []
    archivos_imagenes = []
    archivos_documentos = []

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
                "file_obj": val,
            }
            if ext in [".jpg", ".jpeg", ".png", ".webp", ".avif", ".bmp", ".gif"]:
                doc_obj["es_imagen"] = True
                archivos_imagenes.append(doc_obj)
            else:
                doc_obj["es_pdf"] = (ext == ".pdf")
                doc_obj["ext"] = ext.replace(".", "").upper() or "DOC"
                archivos_documentos.append(doc_obj)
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
                "file_obj": arch.archivo,
            }
            if "image" in mime or ext in [".jpg", ".jpeg", ".png", ".webp", ".avif", ".bmp", ".gif", ".tif", ".tiff", ".svg"]:
                doc_obj["es_imagen"] = True
                archivos_imagenes.append(doc_obj)
            else:
                doc_obj["es_pdf"] = ("pdf" in mime or ext == ".pdf")
                doc_obj["ext"] = ext.replace(".", "").upper() or "DOC"
                archivos_documentos.append(doc_obj)

    meta_dict = {m["label"].strip().lower(): str(m["valor"]).strip() for m in metadatos_limpios}
    nombre_cat_display = dict(Expediente.CATEGORIAS_CHOICES).get(cat, cat)
    categoria_secundaria = nombre_cat_display
    titulo_principal = nombre_cat_display
    subtitulo_display = ""
    identificador_clave = ""

    categoria_secundaria, identificador_clave, subtitulo_display, titulo_principal = titulos_por_categoria(cat, categoria_secundaria, datos_tabla, detalle, identificador_clave, meta_dict, metadatos_limpios, subtitulo_display, titulo_principal, trabajador)

    total_archivos = len(archivos_imagenes) + len(archivos_documentos)

    return {
        "expediente": exp,
        "detalle": detalle,
        "datos_tabla": datos_tabla,
        "metadatos_limpios": metadatos_limpios,
        "archivos_imagenes": archivos_imagenes,
        "archivos_documentos": archivos_documentos,
        "total_archivos": total_archivos,
        "titulo_principal": titulo_principal,
        "categoria_secundaria": categoria_secundaria,
        "identificador_clave": identificador_clave,
        "subtitulo_display": subtitulo_display,
    }

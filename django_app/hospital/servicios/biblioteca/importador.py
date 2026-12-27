import html
import os

from django.utils.html import escape


def extraer_contenido_archivo(archivo, titulo=""):
    nombre = getattr(archivo, "name", str(archivo))
    ext = os.path.splitext(nombre)[1].lower()

    if ext == ".pdf":
        return _resumen_pdf(archivo, titulo)
    elif ext == ".docx":
        return _extraer_word(archivo, titulo)
    elif ext == ".txt":
        return _extraer_txt(archivo, titulo)
    elif ext in (".png", ".jpg", ".jpeg", ".webp"):
        return _extraer_imagen(archivo, titulo)
    else:
        return _banner_generico(archivo, titulo)


def _resumen_pdf(archivo, titulo):
    paginas = None
    try:
        import fitz

        if hasattr(archivo, "read"):
            pos = archivo.tell() if hasattr(archivo, "tell") else None
            datos = archivo.read()
            if pos is not None and hasattr(archivo, "seek"):
                archivo.seek(0)
            with fitz.open(stream=datos, filetype="pdf") as pdf_doc:
                paginas = len(pdf_doc)
        else:
            with fitz.open(str(archivo)) as pdf_doc:
                paginas = len(pdf_doc)
    except Exception:
        paginas = None

    nombre = getattr(archivo, "name", "documento.pdf")
    tam_kb = round(getattr(archivo, "size", 0) / 1024, 1)
    etiqueta_pags = f" · {paginas} {'página' if paginas == 1 else 'páginas'}" if paginas else ""
    return (
        f'<div class="documento-importado-banner p-4 text-center border rounded bg-light my-3">'
        f'<i class="fas fa-file-pdf text-danger fa-3x mb-3"></i>'
        f'<h4 class="font-weight-bold text-dark">{escape(titulo or os.path.basename(nombre))}</h4>'
        f'<p class="text-muted small mb-2">PDF sellado: <strong>{escape(os.path.basename(nombre))}</strong> ({tam_kb} KB{etiqueta_pags})</p>'
        f'<p class="text-secondary small mb-0">Documento institucional listo para lectura fiel y descarga.</p>'
        f'</div>'
    )


def _renderizar_runs_parrafo(parrafo):
    partes = []
    for run in parrafo.runs:
        txt = html.escape(run.text or "")
        if not txt:
            continue
        txt = txt.replace("\n", "<br>")
        if run.bold:
            txt = f"<strong>{txt}</strong>"
        if run.italic:
            txt = f"<em>{txt}</em>"
        if run.underline:
            txt = f"<u>{txt}</u>"
        partes.append(txt)
    if partes:
        return "".join(partes)
    return html.escape((parrafo.text or "").strip())


def _renderizar_tabla_word(tabla):
    filas_html = []
    for idx_fila, fila in enumerate(tabla.rows):
        celda_tag = "th" if idx_fila == 0 else "td"
        estilo_celda = (
            "border:1px solid #cbd5e1; padding:6px 10px; background:#f8fafc; font-weight:bold;"
            if idx_fila == 0
            else "border:1px solid #cbd5e1; padding:6px 10px;"
        )
        celdas = [
            f'<{celda_tag} style="{estilo_celda}">{html.escape(c.text.strip()).replace(chr(10), "<br>")}</{celda_tag}>'
            for c in fila.cells
        ]
        filas_html.append(f'<tr>{"".join(celdas)}</tr>')
    if not filas_html:
        return ""
    return (
        f'<table class="table table-bordered my-3" style="width:100%; border-collapse:collapse;">\n'
        f'{"".join(filas_html)}\n'
        f'</table>'
    )


def _extraer_word(archivo, titulo):
    try:
        import docx
        from docx.oxml.table import CT_Tbl
        from docx.oxml.text.paragraph import CT_P
        from docx.table import Table
        from docx.text.paragraph import Paragraph

        if hasattr(archivo, "read"):
            pos = archivo.tell() if hasattr(archivo, "tell") else None
            doc = docx.Document(archivo)
            if pos is not None and hasattr(archivo, "seek"):
                archivo.seek(0)
        else:
            doc = docx.Document(str(archivo))

        bloques = []
        lista_actual_tag = None
        items_lista = []

        def cerrar_lista():
            nonlocal lista_actual_tag, items_lista
            if lista_actual_tag and items_lista:
                bloques.append(
                    f'<{lista_actual_tag} style="margin:0.6rem 0; padding-left:1.8rem; line-height:1.6;">'
                    f'{"".join(items_lista)}</{lista_actual_tag}>'
                )
            lista_actual_tag = None
            items_lista = []

        for child in doc.element.body.iterchildren():
            if isinstance(child, CT_P):
                p = Paragraph(child, doc)
                texto_plano = (p.text or "").strip()
                if not texto_plano:
                    cerrar_lista()
                    continue

                contenido_fmt = _renderizar_runs_parrafo(p)
                estilo = (p.style.name if p.style else "").lower()

                es_lista_num = "list number" in estilo or "lista con números" in estilo
                es_lista_bul = "list bullet" in estilo or "lista con viñetas" in estilo or "list paragraph" in estilo
                if es_lista_num or es_lista_bul:
                    tag_deseado = "ol" if es_lista_num else "ul"
                    if lista_actual_tag and lista_actual_tag != tag_deseado:
                        cerrar_lista()
                    lista_actual_tag = tag_deseado
                    items_lista.append(f'<li style="margin-bottom:0.35rem; text-align:justify;">{contenido_fmt}</li>')
                    continue

                cerrar_lista()
                if "heading 1" in estilo or "título 1" in estilo:
                    bloques.append(
                        f'<h2 style="font-weight:bold; margin-top:1.4rem; margin-bottom:0.6rem; color:#1e293b;">{contenido_fmt}</h2>'
                    )
                elif "heading 2" in estilo or "título 2" in estilo:
                    bloques.append(
                        f'<h3 style="font-weight:bold; margin-top:1.1rem; margin-bottom:0.5rem; color:#334155;">{contenido_fmt}</h3>'
                    )
                elif "heading" in estilo or "título" in estilo:
                    bloques.append(
                        f'<h4 style="font-weight:bold; margin-top:0.9rem; margin-bottom:0.4rem; color:#475569;">{contenido_fmt}</h4>'
                    )
                else:
                    bloques.append(
                        f'<p style="margin-bottom:0.8rem; text-align:justify; line-height:1.6; color:#0f172a;">{contenido_fmt}</p>'
                    )

            elif isinstance(child, CT_Tbl):
                cerrar_lista()
                tabla_html = _renderizar_tabla_word(Table(child, doc))
                if tabla_html:
                    bloques.append(tabla_html)

        cerrar_lista()
        if bloques:
            return "\n".join(bloques)
    except Exception:
        pass
    return _banner_generico(archivo, titulo)


def _extraer_txt(archivo, titulo):
    try:
        if hasattr(archivo, "read"):
            pos = archivo.tell() if hasattr(archivo, "tell") else None
            datos = archivo.read()
            if pos is not None and hasattr(archivo, "seek"):
                archivo.seek(0)
        else:
            with open(str(archivo), "rb") as f:
                datos = f.read()

        try:
            texto = datos.decode("utf-8")
        except UnicodeDecodeError:
            texto = datos.decode("latin-1", errors="replace")

        parrafos = [p.strip() for p in texto.split("\n\n") if p.strip()]
        html_p = [
            f'<p style="margin-bottom:0.8rem; text-align:justify; line-height:1.6;">{html.escape(p).replace(chr(10), "<br>")}</p>'
            for p in parrafos
        ]
        return "\n".join(html_p)
    except Exception:
        return _banner_generico(archivo, titulo)


def _extraer_imagen(archivo, titulo):
    try:
        url = getattr(archivo, "url", None)
        nombre = getattr(archivo, "name", "imagen")
        if url:
            return (
                f'<div class="text-center my-3">'
                f'<img src="{escape(url)}" class="img-fluid rounded shadow" style="max-height:85vh; width:auto;" alt="{escape(titulo or os.path.basename(nombre))}">'
                f'</div>'
            )
    except Exception:
        pass
    return _banner_generico(archivo, titulo)


def _banner_generico(archivo, titulo):
    nombre = getattr(archivo, "name", "archivo")
    tam_kb = round(getattr(archivo, "size", 0) / 1024, 1)
    return (
        f'<div class="documento-importado-banner p-4 text-center border rounded bg-light my-3">'
        f'<i class="fas fa-file-alt text-primary fa-3x mb-3"></i>'
        f'<h4 class="font-weight-bold text-dark">{escape(titulo or os.path.basename(nombre))}</h4>'
        f'<p class="text-muted small mb-2">Archivo digital adjunto: <strong>{escape(os.path.basename(nombre))}</strong> ({tam_kb} KB)</p>'
        f'<p class="text-secondary small mb-0">Documento importado listo para consulta y descarga institucional.</p>'
        f'</div>'
    )

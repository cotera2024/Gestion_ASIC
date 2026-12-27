# aqui solo reportlab pq las constancias son fijas y es mucho mas rapido el otro xhtml2pdf se usa pa tinymce q son dinamicas y es mas facil pero los trabajadores usan mil veces mas las constancias
from io import BytesIO
import os
import re
from xml.sax.saxutils import escape

from hospital.carga_diferida import Diferido

PIL_Image = Diferido("PIL.Image")

MESES_ES = (
    "",
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


def _limpiar_parentesis(valor) -> str:
    return re.sub(r"\s*\(.*?\)", "", str(valor or "")).strip()


def _texto(valor, defecto="Sin Datos") -> str:
    cadena = str(valor or "").strip()
    return escape(cadena if cadena else defecto)


def _cargar_logo_reportlab(campo_imagen, max_ancho_pt=85.0, max_alto_pt=78.0):
    from reportlab.platypus import Image as RLImage, Paragraph
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib import colors

    def _placeholder():
        estilo = ParagraphStyle(
            "LogoVacio",
            fontName="Helvetica",
            fontSize=18,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#999999"),
        )
        return Paragraph(" ", estilo)

    if not campo_imagen:
        return _placeholder()

    ruta = None
    try:
        ruta = campo_imagen.path
    except Exception:
        ruta = None

    if not ruta or not os.path.exists(ruta):
        return _placeholder()

    try:
        with PIL_Image.open(ruta) as img:
            ancho_px, alto_px = img.size
            if ancho_px <= 0 or alto_px <= 0:
                return _placeholder()
            escala = min(max_ancho_pt / float(ancho_px), max_alto_pt / float(alto_px))
            ancho_final = max(1.0, ancho_px * escala)
            alto_final = max(1.0, alto_px * escala)

            buf = BytesIO()
            fmt = (img.format or "").upper()
            if fmt in ("PNG", "JPEG", "JPG"):
                with open(ruta, "rb") as f:
                    buf.write(f.read())
            else:
                img_conv = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
                img_conv.save(buf, format="PNG")
            buf.seek(0)
            return RLImage(buf, width=ancho_final, height=alto_final)
    except Exception:
        return _placeholder()


def _construir_encabezado(config, ancho_util):
    from reportlab.platypus import Table, TableStyle

    izq = _cargar_logo_reportlab(getattr(config, "logo_izq", None) if config else None)
    centro = _cargar_logo_reportlab(getattr(config, "logo_centro", None) if config else None)
    der = _cargar_logo_reportlab(getattr(config, "logo_der", None) if config else None)

    tabla = Table([[izq, centro, der]], colWidths=[ancho_util / 3.0] * 3)
    tabla.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (0, 0), "LEFT"),
                ("ALIGN", (1, 0), (1, 0), "CENTER"),
                ("ALIGN", (2, 0), (2, 0), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return tabla


def _construir_firmas(izq_html, der_html, ancho_util, estilo_izq, estilo_der):
    from reportlab.platypus import Paragraph, Table, TableStyle

    tabla = Table(
        [[Paragraph(izq_html, estilo_izq), Paragraph(der_html, estilo_der)]],
        colWidths=[ancho_util / 2.0, ancho_util / 2.0],
    )
    tabla.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return tabla


def generar_constancia_reportlab(tipo, trabajador, config, fecha_actual, sueldo_cargo="") -> bytes:
    # Arma los PDF fijos (trabajo, aceptacion, ubicacion) directo con ReportLab porque es mucho más rápido que xhtml2pdf
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    salida = BytesIO()
    margen = 2.0 * cm
    doc = SimpleDocTemplate(
        salida,
        pagesize=letter,
        leftMargin=margen,
        rightMargin=margen,
        topMargin=margen,
        bottomMargin=margen,
        title=f"Constancia {tipo}",
    )
    ancho_util = doc.width

    estilo_titulo = ParagraphStyle(
        "TituloConstancia",
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=18,
        alignment=TA_CENTER,
        spaceBefore=14,
        spaceAfter=22,
    )
    estilo_cuerpo = ParagraphStyle(
        "CuerpoConstancia",
        fontName="Helvetica",
        fontSize=11.5,
        leading=17.5,
        alignment=TA_JUSTIFY,
        spaceAfter=14,
    )
    estilo_firma_izq = ParagraphStyle(
        "FirmaIzq",
        fontName="Helvetica",
        fontSize=10.5,
        leading=14,
        alignment=TA_LEFT,
    )
    estilo_firma_der = ParagraphStyle(
        "FirmaDer",
        fontName="Helvetica",
        fontSize=10.5,
        leading=14,
        alignment=TA_RIGHT,
    )
    estilo_pie = ParagraphStyle(
        "PieConstancia",
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        alignment=TA_CENTER,
        spaceBefore=18,
    )

    talento_nombre = _texto(getattr(config, "talento_nombre", ""))
    talento_cedula = _texto(getattr(config, "talento_cedula", ""))
    talento_cargo = _texto(getattr(config, "talento_cargo", ""))
    director_nombre = _texto(getattr(config, "director_nombre", ""))
    director_cedula = _texto(getattr(config, "director_cedula", ""))
    director_cargo = _texto(getattr(config, "director_cargo", ""))
    municipio = _texto(getattr(config, "municipio", ""))
    parroquia = _texto(getattr(config, "parroquia", ""))
    estado = _texto(getattr(config, "estado", ""))
    plantel = _texto(getattr(config, "nombre_plantel", ""))
    plantel_corto = _texto(getattr(config, "nombre_plantel", ""), defecto="ASIC")
    pie_texto = (getattr(config, "pie_texto", "") or "").strip()

    nombres_completos = escape(f"{getattr(trabajador, 'nombres', '')} {getattr(trabajador, 'apellidos', '')}".strip())
    cedula = escape(str(getattr(trabajador, "cedula", "") or ""))
    cargo_limpio = escape(_limpiar_parentesis(getattr(trabajador, "cargo", "")))
    tipo_personal = escape(str(getattr(trabajador, "tipo_personal", "") or ""))
    codigo = escape(str(getattr(trabajador, "codigo", "") or ""))
    fecha_ing = getattr(trabajador, "fecha_ingreso", None)
    fecha_ing_str = fecha_ing.strftime("%d/%m/%Y") if fecha_ing else "Sin Datos"
    dia = fecha_actual.strftime("%d")
    mes = MESES_ES[fecha_actual.month]
    anio = fecha_actual.strftime("%Y")

    elementos = [_construir_encabezado(config, ancho_util), Spacer(1, 8)]

    if tipo == "trabajo":
        sueldo_txt = (
            f"{escape(str(sueldo_cargo))} Bs."
            if sueldo_cargo and str(sueldo_cargo).strip() != "No especificado"
            else "No especificado"
        )
        elementos.append(Paragraph("<u>CONSTANCIA DE TRABAJO</u>", estilo_titulo))
        elementos.append(
            Paragraph(
                f"Quienes suscriben, {talento_nombre} Venezolana portadora de la cédula de identidad "
                f"{talento_cedula}, {talento_cargo} y {director_nombre}, portadora de la cédula de identidad "
                f"{director_cedula}, actuando en su carácter de {director_cargo}, "
                f"Municipio {municipio}, Estado {estado}, por medio de la presente hago constar que el(la) ciudadano(a): "
                f"<b>{nombres_completos}</b>, Venezolano(a), mayor de edad, titular de la Cédula de Identidad "
                f"N° {cedula}, presta sus servicios en esta Institución de Salud desde el {fecha_ing_str} "
                f"hasta la fecha actual, con cargo de {cargo_limpio} en calidad de {tipo_personal}, "
                f"código de nómina {codigo}, devengando un salario básico mensual de {sueldo_txt}",
                estilo_cuerpo,
            )
        )
        elementos.append(
            Paragraph(
                f"Constancia que se expide a solicitud de parte interesada en {municipio}, "
                f"a los {dia} días del mes de {mes} del año {anio}.",
                estilo_cuerpo,
            )
        )
        elementos.append(Spacer(1, 56))
        izq = f"____________________________<br/>{talento_nombre}<br/>{talento_cargo}<br/>{plantel}"
        der = f"____________________________<br/>{director_nombre}<br/>{director_cargo}<br/>GACETA OFICIAL N° 42628 fecha: 15/05/2023"
        elementos.append(_construir_firmas(izq, der, ancho_util, estilo_firma_izq, estilo_firma_der))
        if pie_texto:
            elementos.append(Paragraph(escape(pie_texto), estilo_pie))

    elif tipo == "aceptacion":
        saludo = _texto(
            getattr(config, "saludo", ""),
            defecto="Bolivariano, patriótico, socialista, Antimperialista, profundamente Chavista y Madurista",
        )
        elementos.append(Paragraph("<u>CONSTANCIA DE ACEPTACIÓN</u>", estilo_titulo))
        elementos.append(Paragraph(f"{municipio}, {fecha_actual.strftime('%d/%m/%Y')}", estilo_cuerpo))
        elementos.append(
            Paragraph(
                f"<b>Ciudadana:</b> {director_nombre}<br/>"
                f"<b>Directora de {plantel}</b><br/>"
                f"Su despacho.-",
                estilo_cuerpo,
            )
        )
        elementos.append(
            Paragraph(
                f"Tengo el agrado de dirigirme a usted, en la oportunidad de expresarle un cordial saludo {saludo}.",
                estilo_cuerpo,
            )
        )
        elementos.append(
            Paragraph(
                f"Sirva la presente para hacer de su conocimiento que no tenemos ninguna objeción en aceptar al "
                f"ciudadano(a) <b>{nombres_completos}</b>, titular de la Cédula de Identidad N° V-{cedula}, "
                f"para cumplir funciones inherentes a su cargo en {plantel} ubicado en el Municipio {municipio}, "
                f"Parroquia {parroquia}, {estado}.",
                estilo_cuerpo,
            )
        )
        elementos.append(Paragraph("Sin otro particular a que hacer referencia se suscribe de usted.", estilo_cuerpo))
        elementos.append(Spacer(1, 48))
        izq = f"____________________________<br/>{director_nombre}<br/>Directora de {plantel_corto}"
        der = f"____________________________<br/>{talento_nombre}<br/>Coord. Talento Humano"
        elementos.append(_construir_firmas(izq, der, ancho_util, estilo_firma_izq, estilo_firma_der))

    elif tipo == "ubicacion":
        elementos.append(Paragraph("<u>CONSTANCIA DE UBICACIÓN FÍSICA</u>", estilo_titulo))
        elementos.append(
            Paragraph(
                f"Quienes suscriben, Jefe de la Oficina de Talento Humano y Director o Coordinador (Hospital o ASIC), "
                f"por medio de la presente hacen constar que el/la ciudadano(a) <b>{nombres_completos}</b>, "
                f"titular de la Cédula de Identidad N° V-<b>{cedula}</b>, Cargo: <b>{cargo_limpio}</b>, "
                f"ingresó al Ministerio del Poder Popular para la Salud desde el día <b>{fecha_ing_str}</b> "
                f"y presta sus servicios en esta Institución de salud hasta la presente fecha.",
                estilo_cuerpo,
            )
        )
        elementos.append(
            Paragraph(
                f"Constancia que se expide en el municipio {municipio}, a los <b>{dia}</b> días del "
                f"<b>{mes}</b> del <b>{anio}</b>.",
                estilo_cuerpo,
            )
        )
        elementos.append(Spacer(1, 56))
        izq = f"____________________________<br/>{talento_nombre}<br/>{talento_cargo}<br/>{plantel}"
        der = f"____________________________<br/>{director_nombre}<br/>{director_cargo}<br/>{plantel}"
        elementos.append(_construir_firmas(izq, der, ancho_util, estilo_firma_izq, estilo_firma_der))
    else:
        raise ValueError(f"Tipo de constancia no soportado: {tipo}")

    doc.build(elementos)
    return salida.getvalue()

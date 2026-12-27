from datetime import datetime
from io import BytesIO
import logging

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse

from hospital.carga_diferida import Diferido
from hospital.models import Trabajador
from hospital.nucleo.json_rapido import de_json
from hospital.nucleo.reglas import entero_o_none
from hospital.servicios.personal.listados import ESTATUS_LIST, obtener_trabajadores_por_estatus
from hospital.servicios.planillas.respuestas import sanitizar_formula_excel

logger = logging.getLogger(__name__)

xlsxwriter = Diferido("xlsxwriter")


def _sin_guion(valor):
    return "" if valor == "-" else valor or ""


def _datos_de_trabajador(t):
    return [
        t["nombres"],
        t["apellidos"],
        t["cedula"],
        t["sexo"] or "",
        _sin_guion(t["fecha_nacimiento_str"]),
        t["edad"] or "",
        _sin_guion(t["grado_instruccion_nombre"]),
        _sin_guion(t["cargo_nombre"]),
        t["tipo_personal"] or "",
        t["codigo"] or "",
        _sin_guion(t["fecha_ingreso_str"]),
        _sin_guion(t["serial_carnet"]),
        _sin_guion(t["codigo_carnet"]),
        t["años_servicio"] or "",
        t["estatus"] or "",
        t["ubicacion_fisica"] or "",
        t["dependencia"] or "",
        _sin_guion(t["funciones_descripcion"]),
        t["direccion"],
        t["telefono"],
        t["correo"],
        t["centro_votacion"] or "",
    ]


def _construir_excel_streaming(titulo_hoja, columnas, filas_iter):
    output = BytesIO()
    wb = xlsxwriter.Workbook(output, {"in_memory": True, "constant_memory": True, "remove_timezone": True})
    ws = wb.add_worksheet(titulo_hoja[:31])

    fmt_header = wb.add_format({
        "bold": True,
        "bg_color": "#DDDDDD",
        "border": 1,
        "align": "center",
        "valign": "vcenter",
        "text_wrap": True,
    })
    fmt_celda = wb.add_format({
        "border": 1,
        "align": "center",
        "valign": "vcenter",
        "text_wrap": True,
    })

    anchos = [len(str(c)) for c in columnas]
    for col_idx, col_name in enumerate(columnas):
        ws.write(0, col_idx, col_name, fmt_header)

    for row_idx, datos in enumerate(filas_iter, start=1):
        for col_idx, dato in enumerate(datos):
            valor = sanitizar_formula_excel(dato)
            ws.write(row_idx, col_idx, valor, fmt_celda)
            largo = len(str(valor)) if valor else 0
            if col_idx < len(anchos) and largo > anchos[col_idx]:
                anchos[col_idx] = largo

    for col_idx, ancho in enumerate(anchos):
        ws.set_column(col_idx, col_idx, min(ancho + 2, 35))

    wb.close()
    return output.getvalue()


def exportar_trabajadores_excel(request):
    columnas = [
        "Nro",
        "Nombres",
        "Apellidos",
        "Cédula",
        "Sexo",
        "Fecha Nac.",
        "Edad",
        "Grado Instrucción",
        "Cargo",
        "Tipo Personal",
        "Código",
        "Fecha Ingreso",
        "Serial Carnet",
        "Código Carnet",
        "Años Servicio",
        "Estatus",
        "Ubicación",
        "Dependencia",
        "Funciones",
        "Dirección",
        "Teléfono",
        "Correo",
        "Centro Votación",
        "Fecha Estatus",
        "Motivo Estatus",
    ]

    registros = sorted(
        (t for estatus in ESTATUS_LIST for t in de_json(obtener_trabajadores_por_estatus(estatus))),
        key=lambda t: t["id"],
    )

    def filas():
        for numero, t in enumerate(registros, start=1):
            es_activo = t["estatus"].lower() == "activo"
            yield [
                numero,
                *_datos_de_trabajador(t),
                "" if es_activo else _sin_guion(t["fecha_egreso_str"]),
                "" if es_activo else _sin_guion(t["motivo_egreso"]),
            ]

    contenido = _construir_excel_streaming("Trabajadores", columnas, filas())
    response = HttpResponse(
        contenido,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = "attachment; filename=planilla_trabajadores.xlsx"
    return response


def exportar_trabajadores_por_estatus(request, estatus_filtro):
    columnas = [
        "Nro",
        "Nombres",
        "Apellidos",
        "Cédula",
        "Sexo",
        "Fecha Nac.",
        "Edad",
        "Grado Instrucción",
        "Cargo",
        "Tipo Personal",
        "Código",
        "Fecha Ingreso",
        "Serial Carnet",
        "Código Carnet",
        "Años Servicio",
        "Estatus",
        "Ubicación",
        "Dependencia",
        "Funciones",
        "Dirección",
        "Teléfono",
        "Correo",
        "Centro Votación",
    ]

    titulos_extras_por_estatus = {
        "jubilado": ["Fecha Jubilación", "Motivo de Jubilación"],
        "egresado": ["Fecha Egreso", "Motivo de Egreso"],
        "fallecido": ["Fecha Fallecimiento", "Causa de Fallecimiento"],
        "reposo": ["Fecha Inicio Reposo", "Motivo del Reposo"],
        "incapacitado": ["Fecha Incapacidad", "Motivo de Incapacidad"],
        "suspendido": ["Fecha Suspensión", "Motivo de Suspensión"],
    }

    estatus_clean = estatus_filtro.lower()
    if estatus_clean != "activo":
        columnas_extra = titulos_extras_por_estatus.get(estatus_clean, ["Fecha del Estatus", "Motivo/Detalle"])
        columnas.extend(columnas_extra)

    def filas():
        for numero, t in enumerate(de_json(obtener_trabajadores_por_estatus(estatus_clean)), start=1):
            datos = [numero, *_datos_de_trabajador(t)]
            if estatus_clean != "activo":
                datos.extend([_sin_guion(t["fecha_egreso_str"]), _sin_guion(t["motivo_egreso"])])
            yield datos

    contenido = _construir_excel_streaming(f"Trabajadores {estatus_filtro.capitalize()}", columnas, filas())
    response = HttpResponse(
        contenido,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f"attachment; filename=trabajadores_{estatus_clean}.xlsx"
    return response


def exportar_activos_excel(request):
    return exportar_trabajadores_por_estatus(request, "activo")


def exportar_jubilados_excel(request):
    return exportar_trabajadores_por_estatus(request, "jubilado")


def exportar_egresados_excel(request):
    return exportar_trabajadores_por_estatus(request, "egresado")


def exportar_fallecidos_excel(request):
    return exportar_trabajadores_por_estatus(request, "fallecido")


def exportar_reposo_excel(request):
    return exportar_trabajadores_por_estatus(request, "reposo")


def exportar_incapacitados_excel(request):
    return exportar_trabajadores_por_estatus(request, "incapacitado")


def exportar_suspendidos_excel(request):
    return exportar_trabajadores_por_estatus(request, "suspendido")


COLUMNAS_FICHA = {
    "nombres_apellidos": "Nombres y Apellidos",
    "cedula": "Cédula",
    "sexo": "Sexo",
    "fecha_nacimiento": "Fecha Nacimiento",
    "edad": "Edad",
    "grado_instruccion": "Grado Instrucción",
    "cargo": "Cargo",
    "codigo": "Código",
    "tipo_personal": "Tipo Personal",
    "fecha_ingreso": "Fecha Ingreso",
    "años_servicio": "Años Servicio",
    "estatus": "Estatus",
    "ubicacion_fisica": "Ubicación Física",
    "dependencia": "Dependencia",
    "centro_votacion": "Centro Votación",
    "telefono": "Teléfono",
    "correo": "Correo",
    "direccion": "Dirección",
    "funciones": "Funciones",
    "serial_carnet": "Serial Carnet",
    "codigo_carnet": "Código Carnet",
    "fecha_egreso": "Fecha Estatus",
    "motivo_egreso": "Motivo Estatus",
}


@login_required
def exportar_fichas_excel(request):
    if request.method != "POST":
        return HttpResponse("Método no permitido", status=405)

    ids_raw = request.POST.get("selected_ids", "")
    columnas_raw = request.POST.get("selected_columns", "")

    def parse_param(param):
        param = str(param).strip()
        if not param:
            return []
        try:
            parsed = de_json(param)
            return parsed if isinstance(parsed, list) else [parsed]
        except (ValueError, TypeError):
            pass

        if "," in param:
            return [p.strip() for p in param.split(",") if p.strip()]

        return [param]

    try:
        ids = [i for i in (entero_o_none(x) for x in parse_param(ids_raw)) if i is not None]
        columnas = [c for c in parse_param(columnas_raw) if isinstance(c, str) and c in COLUMNAS_FICHA]
    except Exception as e:
        logger.error("ERROR al procesar parámetros: %s", e)
        return HttpResponse("Error procesando parámetros", status=400)

    if not ids:
        return HttpResponse("No seleccionaste trabajadores.", status=400)
    if not columnas:
        return HttpResponse("Selecciona al menos una columna válida.", status=400)

    trabajadores = list(
        Trabajador.objects.select_related("grado_instruccion", "cargo", "funciones").filter(id__in=ids)
    )

    output = BytesIO()
    wb = xlsxwriter.Workbook(output, {"in_memory": True, "remove_timezone": True})
    ws = wb.add_worksheet("Fichas")

    fmt_title = wb.add_format({"font_size": 14, "bold": True, "font_color": "#FFFFFF", "bg_color": "#0D6EFD", "align": "left", "valign": "vcenter"})
    fmt_subtitle = wb.add_format({"font_size": 10, "font_color": "#FFFFFF", "bg_color": "#0D6EFD", "align": "left", "valign": "vcenter"})
    fmt_header = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#0D6EFD", "align": "center", "valign": "vcenter", "border": 1, "border_color": "#CCCCCC"})

    def _crear_formatos_fila(bg):
        base = {"bg_color": bg, "border": 1, "border_color": "#CCCCCC"}
        return {
            "fecha": wb.add_format({**base, "num_format": "dd/mm/yyyy", "align": "center", "valign": "vcenter"}),
            "centro": wb.add_format({**base, "align": "center", "valign": "vcenter"}),
            "wrap": wb.add_format({**base, "text_wrap": True, "valign": "top"}),
            "izq": wb.add_format({**base, "align": "left", "valign": "top", "text_wrap": True}),
        }

    fmts_par = _crear_formatos_fila("#FFFFFF")
    fmts_impar = _crear_formatos_fila("#F3F6FB")

    report_title = "Fichas de Trabajadores"
    ts = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    subtitle = f"Generado: {ts}    •    Total seleccionados: {len(trabajadores)}"
    header_names = [COLUMNAS_FICHA.get(c, c) for c in columnas]
    last_col_idx = max(len(header_names) - 1, 0)

    if last_col_idx > 0:
        ws.merge_range(0, 0, 0, last_col_idx, report_title, fmt_title)
        ws.merge_range(1, 0, 1, last_col_idx, subtitle, fmt_subtitle)
    else:
        ws.write(0, 0, report_title, fmt_title)
        ws.write(1, 0, subtitle, fmt_subtitle)
    ws.set_row(0, 26)
    ws.set_row(1, 18)

    header_row = 2
    for col_idx, h in enumerate(header_names):
        ws.write(header_row, col_idx, h, fmt_header)

    ws.autofilter(header_row, 0, header_row + len(trabajadores), last_col_idx)
    ws.freeze_panes(header_row + 1, 0)

    col_maxlens = [len(h) for h in header_names]
    for idx_fila, t in enumerate(trabajadores):
        es_activo = t.estatus and t.estatus.lower() == "activo"
        fmts = fmts_par if (idx_fila % 2 == 0) else fmts_impar
        row_idx = header_row + 1 + idx_fila

        for col_idx, c in enumerate(columnas):
            if c == "nombres_apellidos":
                value = f"{t.nombres or ''} {t.apellidos or ''}".strip()
            elif c == "sexo":
                value = t.get_sexo_display() if hasattr(t, "get_sexo_display") else getattr(t, "sexo", "")
            elif c == "tipo_personal":
                value = t.get_tipo_personal_display() if hasattr(t, "get_tipo_personal_display") else getattr(t, "tipo_personal", "")
            elif c == "grado_instruccion":
                value = t.grado_instruccion.nombre if t.grado_instruccion else ""
            elif c == "cargo":
                value = t.cargo.nombre if t.cargo else ""
            elif c == "funciones":
                value = t.funciones.descripcion if t.funciones else ""
            elif c == "fecha_nacimiento":
                value = t.fecha_nacimiento if t.fecha_nacimiento else ""
            elif c == "fecha_ingreso":
                value = t.fecha_ingreso if t.fecha_ingreso else ""
            elif c == "fecha_egreso":
                value = "" if es_activo else (t.fecha_egreso if t.fecha_egreso else "")
            elif c == "motivo_egreso":
                value = "" if es_activo else (t.motivo_egreso or "")
            elif c == "serial_carnet":
                value = t.serial_carnet or ""
            elif c == "codigo_carnet":
                value = t.codigo_carnet or ""
            else:
                value = getattr(t, c, "") or ""

            if isinstance(value, str):
                value = sanitizar_formula_excel(value)

            if c in ("fecha_nacimiento", "fecha_ingreso", "fecha_egreso"):
                if hasattr(value, "strftime"):
                    ws.write_datetime(row_idx, col_idx, value, fmts["fecha"])
                else:
                    ws.write(row_idx, col_idx, value, fmts["centro"])
            elif c in ("telefono", "cedula", "edad", "años_servicio"):
                ws.write(row_idx, col_idx, value, fmts["centro"])
            elif c in ("direccion", "funciones", "motivo_egreso"):
                ws.write(row_idx, col_idx, value, fmts["wrap"])
            else:
                ws.write(row_idx, col_idx, value, fmts["izq"])

            length = len(str(value)) if value else 0
            if length > col_maxlens[col_idx]:
                col_maxlens[col_idx] = length

    for col_idx, width in enumerate(col_maxlens):
        ws.set_column(col_idx, col_idx, int(min(max(width + 4, 12), 50)))

    wb.close()
    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f"attachment; filename=fichas_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

    logger.info("Excel generado correctamente.")
    return response

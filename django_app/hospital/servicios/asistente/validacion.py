import re
from datetime import date

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils.html import escape

from hospital.nucleo.fechas import calcular_lapso
from hospital.forms.ajustes import CargoForm, CrearSupervisorForm, FuncionesForm, GradoInstruccionForm
from hospital.forms.noticias import NoticiaForm
from hospital.forms.personal import (
    DEPENDENCIA_CHOICES,
    ESTATUS_CHOICES,
    TIPO_PERSONAL_CHOICES,
    TrabajadorForm,
)

EDAD_MAXIMA_FRONT = 100

ESTATUS_VALIDOS = {valor for valor, _ in ESTATUS_CHOICES}
TIPOS_PERSONAL_VALIDOS = {valor for valor, _ in TIPO_PERSONAL_CHOICES}
DEPENDENCIAS_VALIDAS = [valor for valor, _ in DEPENDENCIA_CHOICES if valor]

ESTATUS_MOTIVO_MANUAL = {"egresado", "reposo", "incapacitado", "suspendido"}
MOTIVOS_AUTOMATICOS = {
    "activo": "Registrado en el sistema",
    "jubilado": "Jubilacion",
    "fallecido": "Deceso",
}


def errores_de_formulario(form):
    errores = {}
    for campo, lista in form.errors.items():
        if campo in ("edad", "años_servicio"):
            continue
        errores[campo] = str(lista[0])
    return errores


def html_errores(errores, titulo="Datos que no cumplen las reglas del formulario"):
    filas = []
    for campo, mensaje in errores.items():
        etiqueta = campo.replace("_", " ").capitalize()
        filas.append(f"<li style='margin-bottom:6px;'><strong>{escape(etiqueta)}:</strong> {escape(mensaje)}</li>")
    return f"""
    <div style="margin-bottom:15px; padding:16px 18px; background: rgba(255, 179, 0, 0.08); border-left: 4px solid #ffb300; border-radius: 0 10px 10px 0;">
        <div style="color: #ffb300; font-weight: bold; margin-bottom: 8px;">
            <i class="fas fa-exclamation-triangle me-1"></i> {escape(titulo)}
        </div>
        <ul style="margin-bottom: 8px; color: #fff; font-size: 0.95em;">{"".join(filas)}</ul>
        <div style="color: #e0f7fa; font-size: 0.95em;">Indícame el dato correcto para continuar. No se guardó nada.</div>
    </div>
    """


def datos_form_desde_trabajador(trabajador):
    return {
        "nombres": trabajador.nombres,
        "apellidos": trabajador.apellidos,
        "cedula": trabajador.cedula,
        "direccion": trabajador.direccion,
        "telefono": trabajador.telefono,
        "correo": trabajador.correo,
        "motivo_egreso": trabajador.motivo_egreso,
        "serial_carnet": trabajador.serial_carnet,
        "codigo_carnet": trabajador.codigo_carnet,
        "sexo": trabajador.sexo,
        "fecha_nacimiento": trabajador.fecha_nacimiento,
        "fecha_ingreso": trabajador.fecha_ingreso,
        "edad": trabajador.edad,
        "años_servicio": trabajador.años_servicio,
        "grado_instruccion": trabajador.grado_instruccion_id,
        "cargo": trabajador.cargo_id,
        "funciones": trabajador.funciones_id,
        "codigo": trabajador.codigo,
        "estatus": trabajador.estatus,
        "ubicacion_fisica": trabajador.ubicacion_fisica,
        "dependencia": trabajador.dependencia,
        "centro_votacion": trabajador.centro_votacion,
        "tipo_personal": trabajador.tipo_personal,
    }


def validar_trabajador(datos_form, instancia=None):
    datos = {k: ("" if v is None else v) for k, v in datos_form.items()}
    datos["telefono"] = re.sub(r"[\s\-]", "", str(datos.get("telefono") or ""))

    fnac, fing = datos.get("fecha_nacimiento"), datos.get("fecha_ingreso")
    if isinstance(fnac, date):
        datos["edad"] = max(0, min(120, calcular_lapso(fnac)))
    if isinstance(fing, date):
        datos["años_servicio"] = max(0, min(80, calcular_lapso(fing)))

    form = TrabajadorForm(datos, instance=instancia)
    form.is_valid()
    if isinstance(fnac, date) and calcular_lapso(fnac) > EDAD_MAXIMA_FRONT and not form.has_error("fecha_nacimiento"):
        form.add_error("fecha_nacimiento", f"La edad debe estar entre 18 y {EDAD_MAXIMA_FRONT} años.")
    return form, errores_de_formulario(form)


def construir_trabajador(form, instancia_previa=None):
    es_nuevo = instancia_previa is None
    estatus_prev = None if es_nuevo else instancia_previa["estatus"]
    fecha_prev = None if es_nuevo else instancia_previa["fecha_egreso"]
    motivo_prev = None if es_nuevo else instancia_previa["motivo_egreso"]

    estatus = form.cleaned_data.get("estatus")
    motivo = (form.cleaned_data.get("motivo_egreso") or "").strip()
    trabajador = form.save(commit=False)

    if es_nuevo or estatus_prev != estatus:
        trabajador.fecha_egreso = date.today()
        if estatus in ESTATUS_MOTIVO_MANUAL:
            trabajador.motivo_egreso = motivo
        else:
            trabajador.motivo_egreso = MOTIVOS_AUTOMATICOS.get(estatus, motivo_prev or "")
    else:
        trabajador.fecha_egreso = fecha_prev
        trabajador.motivo_egreso = motivo or motivo_prev
    return trabajador


def validar_supervisor(datos):
    password = datos.get("password") or ""
    form = CrearSupervisorForm({
        "first_name": datos.get("first_name") or "",
        "last_name": datos.get("last_name") or "",
        "username": datos.get("username") or "",
        "password": password,
        "confirm_password": password,
    })
    form.is_valid()
    errores = errores_de_formulario(form)
    correo = (datos.get("email") or "").strip()
    if correo:
        try:
            validate_email(correo)
        except ValidationError:
            errores["email"] = "Ingrese una dirección de correo válida."
    return form, errores


def validar_noticia(titulo, contenido):
    form = NoticiaForm({"titulo": titulo, "contenido": contenido, "activo": True})
    form.is_valid()
    return form, errores_de_formulario(form)


def validar_correo_destino(destinatario):
    destinatario = (destinatario or "").strip()
    if re.search(r"[\r\n]", destinatario):
        return False
    try:
        validate_email(destinatario)
    except ValidationError:
        return False
    return True


def validar_estatus(estatus, motivo):
    errores = {}
    if estatus not in ESTATUS_VALIDOS:
        errores["estatus"] = f"El estatus '{estatus}' no existe en el sistema."
    elif estatus in ["egresado", "suspendido", "reposo", "incapacitado", "fallecido"] and not (motivo or "").strip():
        errores["motivo"] = f"Debe indicar el motivo cuando el estatus del trabajador es '{estatus}'."
    if motivo and len(motivo) > 300:
        errores["motivo"] = "El motivo no puede superar 300 caracteres."
    return errores


def validar_catalogo(entidad, nombre, relacionados, instancia=None):
    if entidad in ("cargo", "cargos"):
        form = CargoForm({"nombre": nombre, "grado": relacionados}, instance=instancia)
    elif entidad in ("grado", "grados", "grado_instruccion"):
        form = GradoInstruccionForm({"nombre": nombre}, instance=instancia)
    else:
        form = FuncionesForm({"descripcion": nombre, "cargo": relacionados}, instance=instancia)
    form.is_valid()
    return errores_de_formulario(form)

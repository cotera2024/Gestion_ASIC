from collections import defaultdict
import logging

from hospital.models import Expediente, Trabajador
from hospital.servicios.personal.listados import invalidar_listados_trabajadores

logger = logging.getLogger(__name__)

REQUISITOS_BASE = 17
VACIOS = ("", "-", "None")


def _con_valor(valor):
    return bool(valor and str(valor).strip() not in VACIOS)


def _datos_personales(t):
    faltantes = []
    if not t.nombres or len(t.nombres.strip()) < 2:
        faltantes.append("Nombres")
    if not t.apellidos or len(t.apellidos.strip()) < 2:
        faltantes.append("Apellidos")
    cedula = t.cedula
    if not cedula or not str(cedula).strip().isdigit() or len(str(cedula).strip()) < 5:
        faltantes.append("Cédula de Identidad")
    if not t.fecha_nacimiento:
        faltantes.append("Fecha de Nacimiento")
    if t.sexo not in ("M", "F"):
        faltantes.append("Sexo")
    return faltantes


def _datos_de_contacto(t):
    faltantes = []
    if not _con_valor(t.telefono) and not _con_valor(t.correo):
        faltantes.append("Medio de Contacto (Teléfono o Correo)")
    if not _con_valor(t.direccion):
        faltantes.append("Dirección de Habitación")
    return faltantes


def _datos_laborales(t):
    faltantes = []
    if not t.fecha_ingreso:
        faltantes.append("Fecha de Ingreso")
    if not t.cargo:
        faltantes.append("Cargo Asignado")
    if not t.funciones:
        faltantes.append("Funciones Asignadas")
    if not t.grado_instruccion:
        faltantes.append("Grado de Instrucción")
    if not t.dependencia or str(t.dependencia).strip() in ("", "-"):
        faltantes.append("Dependencia")
    if not t.ubicacion_fisica or str(t.ubicacion_fisica).strip() in ("", "-"):
        faltantes.append("Ubicación Física")
    return faltantes


def _tiene_archivo(campo):
    return bool(campo and getattr(campo, "name", None))


def _dos_adjuntos(expediente):
    return len(expediente.archivos_adicionales.all()) >= 2


def _tiene_cedula_con_fotos(expedientes):
    for exp in expedientes:
        if exp.categoria != "documentos_identidad":
            continue
        identidad = getattr(exp, "identidad", None)
        if identidad is None:
            if _dos_adjuntos(exp):
                return True
        elif getattr(identidad, "tipo_documento", "") in ("cedula", ""):
            if (_tiene_archivo(identidad.archivo_anverso) and _tiene_archivo(identidad.archivo_reverso)) or _dos_adjuntos(exp):
                return True
    return False


def _tiene_rif(expedientes):
    for exp in expedientes:
        if getattr(getattr(exp, "identidad", None), "tipo_documento", "") == "rif":
            return True
        if any("rif" in (adjunto.nombre_original or "").lower() for adjunto in exp.archivos_adicionales.all()):
            return True
    return False


def _primero_de_categoria(expedientes, categoria):
    return next((e for e in expedientes if e.categoria == categoria), None)


def _tiene_datos_bancarios(expedientes):
    exp = _primero_de_categoria(expedientes, "datos_bancarios")
    if not exp:
        return False
    banco = getattr(exp, "banco", None)
    if banco and len((banco.numero_cuenta or "").strip()) == 20:
        return True
    return bool(exp.archivos_adicionales.all())


def _tiene_residencia(expedientes):
    exp = _primero_de_categoria(expedientes, "residencia")
    if not exp:
        return False
    residencia = getattr(exp, "residencia", None)
    if residencia and (residencia.direccion or residencia.municipio):
        return True
    return bool(exp.archivos_adicionales.all())


def _tiene_informacion_academica(expedientes):
    exp = _primero_de_categoria(expedientes, "info_academica")
    if not exp:
        return False
    return bool(exp.archivos_adicionales.all()) or any(a.titulo_obtenido or a.institucion for a in exp.academica.all())


def _tiene_carnet_con_fotos(expedientes):
    exp = _primero_de_categoria(expedientes, "carnet_patria")
    if not exp:
        return False
    carnet = getattr(exp, "carnet_patria", None)
    if carnet and _tiene_archivo(carnet.imagen_anverso) and _tiene_archivo(carnet.imagen_reverso):
        return True
    return _dos_adjuntos(exp)


def _expedientes_faltantes(t, expedientes, aplica_academico, tiene_carnet):
    requisitos = [
        ("Expediente: Cédula de Identidad (Fotos Anverso y Reverso)", _tiene_cedula_con_fotos),
        ("Expediente: RIF Actualizado", _tiene_rif),
        ("Expediente: Datos Bancarios (Nómina)", _tiene_datos_bancarios),
        ("Expediente: Información de Residencia", _tiene_residencia),
    ]
    if aplica_academico:
        requisitos.append(("Expediente: Información Académica (Título / Soporte)", _tiene_informacion_academica))
    if tiene_carnet:
        requisitos.append(("Expediente: Carnet de la Patria (Fotos Anverso y Reverso)", _tiene_carnet_con_fotos))
    return [nombre for nombre, cumple in requisitos if not cumple(expedientes)]


def expedientes_para_auditar():
    return Expediente.objects.select_related("identidad", "banco", "residencia", "carnet_patria").prefetch_related(
        "archivos_adicionales", "academica"
    )


def auditar_integridad_trabajador(trabajador, guardar=True, expedientes_usuario=None):
    if expedientes_usuario is None:
        expedientes_usuario = list(expedientes_para_auditar().filter(trabajador_id=trabajador.id))

    aplica_academico = str(trabajador.tipo_personal or "").strip().lower() != "obrero"
    tiene_carnet = _con_valor(trabajador.codigo_carnet) or _con_valor(trabajador.serial_carnet)
    faltantes = (
        _datos_personales(trabajador)
        + _datos_de_contacto(trabajador)
        + _datos_laborales(trabajador)
        + _expedientes_faltantes(trabajador, expedientes_usuario, aplica_academico, tiene_carnet)
    )

    total_requisitos = REQUISITOS_BASE + aplica_academico + tiene_carnet
    porcentaje = int((max(0, total_requisitos - len(faltantes)) / total_requisitos) * 100)
    perfil_completo = not faltantes

    if guardar and trabajador.id:
        Trabajador.objects.filter(id=trabajador.id).update(
            perfil_completo=perfil_completo,
            porcentaje_datos=porcentaje,
            campos_faltantes=faltantes
        )
        trabajador.perfil_completo = perfil_completo
        trabajador.porcentaje_datos = porcentaje
        trabajador.campos_faltantes = faltantes

    return {
        "perfil_completo": perfil_completo,
        "porcentaje_datos": porcentaje,
        "campos_faltantes": faltantes
    }


def auditar_integridad_masiva():
    expedientes = defaultdict(list)
    for expediente in expedientes_para_auditar():
        expedientes[expediente.trabajador_id].append(expediente)

    cambiaron = []
    for t in Trabajador.objects.select_related("cargo", "funciones", "grado_instruccion"):
        previo = (t.perfil_completo, t.porcentaje_datos, t.campos_faltantes)
        try:
            r = auditar_integridad_trabajador(t, guardar=False, expedientes_usuario=expedientes[t.id])
        except Exception as e:
            logger.error(f"Error al auditar integridad de trabajador {t.id}: {e}")
            continue
        if previo != (r["perfil_completo"], r["porcentaje_datos"], r["campos_faltantes"]):
            t.perfil_completo, t.porcentaje_datos, t.campos_faltantes = r["perfil_completo"], r["porcentaje_datos"], r["campos_faltantes"]
            cambiaron.append(t)

    if cambiaron:
        Trabajador.objects.bulk_update(cambiaron, ["perfil_completo", "porcentaje_datos", "campos_faltantes"], batch_size=100)
        invalidar_listados_trabajadores()
    return len(cambiaron)

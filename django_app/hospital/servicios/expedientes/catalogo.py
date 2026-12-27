from hospital.forms.expedientes.formacion import (
    SubFormularioCapacitacion,
    SubFormularioEstatusLegal,
    SubFormularioInfoAcademica,
)
from hospital.forms.expedientes.identidad import (
    SubFormularioCarnetPatria,
    SubFormularioDocumentoIdentidad,
    SubFormularioSituacionMilitar,
)
from hospital.forms.expedientes.laboral import (
    SubFormularioDatosAdministrativos,
    SubFormularioDatosBancarios,
    SubFormularioExperiencia,
    SubFormularioSeguridadSocial,
)
from hospital.forms.expedientes.otros import SubFormularioDeclaracionPatrimonio, SubFormularioPersonalizado
from hospital.forms.expedientes.residencia_familia import (
    SubFormularioCargaFamiliar,
    SubFormularioDotacionSocial,
    SubFormularioResidencia,
)
from hospital.forms.expedientes.salud import SubFormularioBioseguridad, SubFormularioSaludPerfil
from hospital.models import (
    BioseguridadSalud,
    Capacitacion,
    CargaFamiliar,
    CarnetPatria,
    CategoriaPersonalizada,
    DatosAdministrativos,
    DatosBancarios,
    DeclaracionPatrimonio,
    DocumentoIdentidad,
    DotacionSocial,
    EstatusLegalProfesional,
    ExperienciaLaboral,
    InfoAcademica,
    Residencia,
    SaludPerfil,
    SeguridadSocial,
    SituacionMilitar,
)


MAX_EXPEDIENTE_FILE_SIZE = 15 * 1024 * 1024
ALLOWED_EXPEDIENTE_EXTENSIONS = {
    ".pdf", ".jpg", ".jpeg", ".png", ".webp", ".avif", ".gif", ".bmp", ".tif", ".tiff", ".svg",
    ".docx", ".xlsx", ".doc", ".xls", ".csv", ".txt", ".rtf", ".odt", ".ods"
}
MAPA_SUBFORMULARIOS = {
    "documentos_identidad": SubFormularioDocumentoIdentidad,
    "carnet_patria": SubFormularioCarnetPatria,
    "situacion_militar": SubFormularioSituacionMilitar,
    "residencia": SubFormularioResidencia,
    "datos_bancarios": SubFormularioDatosBancarios,
    "info_academica": SubFormularioInfoAcademica,
    "estatus_legal": SubFormularioEstatusLegal,
    "capacitacion": SubFormularioCapacitacion,
    "experiencia": SubFormularioExperiencia,
    "datos_administrativos": SubFormularioDatosAdministrativos,
    "seguridad_social": SubFormularioSeguridadSocial,
    "salud_perfil": SubFormularioSaludPerfil,
    "bioseguridad": SubFormularioBioseguridad,
    "declaracion_patrimonio": SubFormularioDeclaracionPatrimonio,
    "carga_familiar": SubFormularioCargaFamiliar,
    "social_uniforme": SubFormularioDotacionSocial,
    "categoria_personalizada": SubFormularioPersonalizado,
}
PREFIJOS_SUBFORMULARIOS = {
    "documentos_identidad": "_identidad",
    "carnet_patria": "_carnet_patria",
    "situacion_militar": "_militar",
    "residencia": "_residencia",
    "datos_bancarios": "_banco",
    "info_academica": "_academica",
    "estatus_legal": "_legal",
    "capacitacion": "_capacitacion",
    "experiencia": "_experiencia",
    "datos_administrativos": "_admin",
    "seguridad_social": "_seguridad",
    "salud_perfil": "_salud",
    "bioseguridad": "_bioseguridad",
    "declaracion_patrimonio": "_patrimonio",
    "carga_familiar": "_carga",
    "social_uniforme": "_social",
    "categoria_personalizada": "_personalizado",
}


def instanciar_subformulario(categoria, prefix_maestro, data=None, files=None):
    subform_cls = MAPA_SUBFORMULARIOS.get(categoria)
    sufijo = PREFIJOS_SUBFORMULARIOS.get(categoria)
    if not subform_cls or not sufijo:
        return None
    prefix = f"{prefix_maestro}{sufijo}"
    if data is not None:
        return subform_cls(data, files, prefix=prefix)
    return subform_cls(prefix=prefix)
MODELOS_DETALLE = {
    "documentos_identidad": DocumentoIdentidad,
    "carnet_patria": CarnetPatria,
    "situacion_militar": SituacionMilitar,
    "residencia": Residencia,
    "datos_bancarios": DatosBancarios,
    "info_academica": InfoAcademica,
    "estatus_legal": EstatusLegalProfesional,
    "capacitacion": Capacitacion,
    "experiencia": ExperienciaLaboral,
    "datos_administrativos": DatosAdministrativos,
    "seguridad_social": SeguridadSocial,
    "salud_perfil": SaludPerfil,
    "bioseguridad": BioseguridadSalud,
    "declaracion_patrimonio": DeclaracionPatrimonio,
    "carga_familiar": CargaFamiliar,
    "social_uniforme": DotacionSocial,
    "categoria_personalizada": CategoriaPersonalizada,
}


def obtener_detalle_expediente(exp):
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
            return getattr(exp, r)
    if exp.academica.exists():
        return exp.academica.first()
    elif exp.capacitacion.exists():
        return exp.capacitacion.first()
    elif exp.experiencia.exists():
        return exp.experiencia.first()
    elif exp.cargas_familiares.exists():
        return exp.cargas_familiares.first()
    return None


def _iterable_from_field(value):
    if value is None:
        return []
    if hasattr(value, "all") and callable(value.all):
        try:
            return list(value.all())
        except Exception:
            return []
    if hasattr(value, "__iter__") and not isinstance(value, (str, bytes)):
        try:
            return list(value)
        except Exception:
            pass
    return [value]


def obtener_campos_visibles(modelo):
    campos_excluidos = ["id", "expediente", "trabajador", "created_at", "updated_at"]
    return [
        field
        for field in modelo._meta.fields
        if field.name not in campos_excluidos and not field.many_to_many
    ]


METADATA_CATEGORIAS_EXPEDIENTE = {
    "documentos_identidad": {
        "icono": "fas fa-id-card",
        "color_tema": "#2563eb",
        "color_gradiente": "linear-gradient(135deg, #1e40af 0%, #3b82f6 100%)",
        "color_bg": "rgba(37, 99, 235, 0.12)",
        "color_sombra": "rgba(37, 99, 235, 0.35)",
        "nombre_defecto": "Documentos de Identidad",
        "campo_subtitulo": ["Tipo de documento", "Número de documento"],
    },
    "carnet_patria": {
        "icono": "fas fa-id-badge",
        "color_tema": "#dc2626",
        "color_gradiente": "linear-gradient(135deg, #991b1b 0%, #ef4444 100%)",
        "color_bg": "rgba(220, 38, 38, 0.12)",
        "color_sombra": "rgba(220, 38, 38, 0.35)",
        "nombre_defecto": "Carnet de la Patria",
        "campo_subtitulo": ["Código", "Serial"],
    },
    "situacion_militar": {
        "icono": "fas fa-shield-alt",
        "color_tema": "#059669",
        "color_gradiente": "linear-gradient(135deg, #065f46 0%, #10b981 100%)",
        "color_bg": "rgba(5, 150, 105, 0.12)",
        "color_sombra": "rgba(5, 150, 105, 0.35)",
        "nombre_defecto": "Situación Militar",
        "campo_subtitulo": ["Estatus militar"],
    },
    "residencia": {
        "icono": "fas fa-home",
        "color_tema": "#0d9488",
        "color_gradiente": "linear-gradient(135deg, #115e59 0%, #14b8a6 100%)",
        "color_bg": "rgba(13, 148, 136, 0.12)",
        "color_sombra": "rgba(13, 148, 136, 0.35)",
        "nombre_defecto": "Información de Residencia",
        "campo_subtitulo": ["Ciudad", "Dirección exacta"],
    },
    "datos_bancarios": {
        "icono": "fas fa-university",
        "color_tema": "#4f46e5",
        "color_gradiente": "linear-gradient(135deg, #3730a3 0%, #6366f1 100%)",
        "color_bg": "rgba(79, 70, 229, 0.12)",
        "color_sombra": "rgba(79, 70, 229, 0.35)",
        "nombre_defecto": "Datos Bancarios",
        "campo_subtitulo": ["Banco", "Tipo de cuenta"],
    },
    "recibos_pago": {
        "icono": "fas fa-receipt",
        "color_tema": "#0284c7",
        "color_gradiente": "linear-gradient(135deg, #075985 0%, #38bdf8 100%)",
        "color_bg": "rgba(2, 132, 199, 0.12)",
        "color_sombra": "rgba(2, 132, 199, 0.35)",
        "nombre_defecto": "Histórico de Pagos",
        "campo_subtitulo": ["Periodo", "Monto"],
    },
    "info_academica": {
        "icono": "fas fa-graduation-cap",
        "color_tema": "#7c3aed",
        "color_gradiente": "linear-gradient(135deg, #5b21b6 0%, #8b5cf6 100%)",
        "color_bg": "rgba(124, 58, 237, 0.12)",
        "color_sombra": "rgba(124, 58, 237, 0.35)",
        "nombre_defecto": "Información Académica",
        "campo_subtitulo": ["Título obtenido", "Nivel educativo", "Institución"],
    },
    "estatus_legal": {
        "icono": "fas fa-balance-scale",
        "color_tema": "#c026d3",
        "color_gradiente": "linear-gradient(135deg, #86198f 0%, #d946ef 100%)",
        "color_bg": "rgba(192, 38, 211, 0.12)",
        "color_sombra": "rgba(192, 38, 211, 0.35)",
        "nombre_defecto": "Estatus Legal y Profesional",
        "campo_subtitulo": ["Colegio profesional", "Número de colegiado", "MPPS"],
    },
    "capacitacion": {
        "icono": "fas fa-award",
        "color_tema": "#d97706",
        "color_gradiente": "linear-gradient(135deg, #92400e 0%, #f59e0b 100%)",
        "color_bg": "rgba(217, 119, 6, 0.12)",
        "color_sombra": "rgba(217, 119, 6, 0.35)",
        "nombre_defecto": "Capacitación Continua",
        "campo_subtitulo": ["Nombre del curso", "Institución"],
    },
    "experiencia": {
        "icono": "fas fa-briefcase",
        "color_tema": "#2563eb",
        "color_gradiente": "linear-gradient(135deg, #1e3a8a 0%, #0284c7 100%)",
        "color_bg": "rgba(37, 99, 235, 0.12)",
        "color_sombra": "rgba(37, 99, 235, 0.35)",
        "nombre_defecto": "Experiencia Laboral",
        "campo_subtitulo": ["Cargo desempeñado", "Empresa u organización"],
    },
    "datos_administrativos": {
        "icono": "fas fa-file-contract",
        "color_tema": "#475569",
        "color_gradiente": "linear-gradient(135deg, #1e293b 0%, #64748b 100%)",
        "color_bg": "rgba(71, 85, 105, 0.12)",
        "color_sombra": "rgba(71, 85, 105, 0.35)",
        "nombre_defecto": "Formatos Administrativos",
        "campo_subtitulo": ["Tipo de contrato", "Condición laboral"],
    },
    "seguridad_social": {
        "icono": "fas fa-user-shield",
        "color_tema": "#0891b2",
        "color_gradiente": "linear-gradient(135deg, #155e75 0%, #06b6d4 100%)",
        "color_bg": "rgba(8, 145, 178, 0.12)",
        "color_sombra": "rgba(8, 145, 178, 0.35)",
        "nombre_defecto": "Seguridad Social",
        "campo_subtitulo": ["Número IVSS", "Cotizaciones"],
    },
    "salud_perfil": {
        "icono": "fas fa-heartbeat",
        "color_tema": "#e11d48",
        "color_gradiente": "linear-gradient(135deg, #9f1239 0%, #f43f5e 100%)",
        "color_bg": "rgba(225, 29, 72, 0.12)",
        "color_sombra": "rgba(225, 29, 72, 0.35)",
        "nombre_defecto": "Perfil de Salud y Vacunación",
        "campo_subtitulo": ["Tipo de sangre", "Patologías", "Alergias"],
    },
    "bioseguridad": {
        "icono": "fas fa-shield-virus",
        "color_tema": "#059669",
        "color_gradiente": "linear-gradient(135deg, #047857 0%, #10b981 100%)",
        "color_bg": "rgba(5, 150, 105, 0.12)",
        "color_sombra": "rgba(5, 150, 105, 0.35)",
        "nombre_defecto": "Bioseguridad y Salud Ocupacional",
        "campo_subtitulo": ["Tipo de requisito", "Institución emisora", "Nº de registro / certificado"],
    },
    "declaracion_patrimonio": {
        "icono": "fas fa-stamp",
        "color_tema": "#b45309",
        "color_gradiente": "linear-gradient(135deg, #78350f 0%, #d97706 100%)",
        "color_bg": "rgba(180, 83, 9, 0.12)",
        "color_sombra": "rgba(180, 83, 9, 0.35)",
        "nombre_defecto": "Declaración Jurada de Patrimonio (CGR)",
        "campo_subtitulo": ["Tipo de declaración", "Nº Certificado / Comprobante CGR", "Ejercicio fiscal"],
    },
    "carga_familiar": {
        "icono": "fas fa-users",
        "color_tema": "#ea580c",
        "color_gradiente": "linear-gradient(135deg, #9a3412 0%, #f97316 100%)",
        "color_bg": "rgba(234, 88, 12, 0.12)",
        "color_sombra": "rgba(234, 88, 12, 0.35)",
        "nombre_defecto": "Carga Familiar",
        "campo_subtitulo": ["Parentesco", "Nombres y apellidos"],
    },
    "social_uniforme": {
        "icono": "fas fa-tshirt",
        "color_tema": "#65a30d",
        "color_gradiente": "linear-gradient(135deg, #3f6212 0%, #84cc16 100%)",
        "color_bg": "rgba(101, 163, 13, 0.12)",
        "color_sombra": "rgba(101, 163, 13, 0.35)",
        "nombre_defecto": "Datos Sociales y Dotación",
        "campo_subtitulo": ["Talla de camisa", "Talla de calzado"],
    },
    "categoria_personalizada": {
        "icono": "fas fa-folder-plus",
        "color_tema": "#9333ea",
        "color_gradiente": "linear-gradient(135deg, #6b21a8 0%, #a855f7 100%)",
        "color_bg": "rgba(147, 51, 234, 0.12)",
        "color_sombra": "rgba(147, 51, 234, 0.35)",
        "nombre_defecto": "Documento Personalizado",
        "campo_subtitulo": ["Nombre del Documento/Categoría"],
    },
}


def obtener_icono_metadata(label):
    lbl = (label or "").lower()
    if any(k in lbl for k in ["cédula", "cedula", "número", "numero", "codigo", "código", "serial", "identidad", "rif", "pasaporte"]):
        return "fas fa-id-card"
    if any(k in lbl for k in ["fecha", "vencimiento", "ingreso", "inicio", "fin", "periodo", "nacimiento"]):
        return "far fa-calendar-alt"
    if any(k in lbl for k in ["banco", "cuenta"]):
        return "fas fa-university"
    if any(k in lbl for k in ["título", "titulo", "grado", "nivel", "institución", "institucion", "educación", "educacion"]):
        return "fas fa-graduation-cap"
    if any(k in lbl for k in ["colegio", "mpps", "legal", "tribunal"]):
        return "fas fa-balance-scale"
    if any(k in lbl for k in ["curso", "capacitación", "capacitacion", "horas"]):
        return "fas fa-award"
    if any(k in lbl for k in ["cargo", "empresa", "laboral", "empleo"]):
        return "fas fa-briefcase"
    if any(k in lbl for k in ["contrato", "condición", "condicion", "administrativo"]):
        return "fas fa-file-contract"
    if any(k in lbl for k in ["sangre", "patolog", "alergia", "salud", "médic", "medic"]):
        return "fas fa-heartbeat"
    if any(k in lbl for k in ["parentesco", "familiar", "hijo", "cónyuge", "conyuge"]):
        return "fas fa-users"
    if any(k in lbl for k in ["talla", "camisa", "pantalón", "pantalon", "calzado", "uniforme"]):
        return "fas fa-tshirt"
    if any(k in lbl for k in ["dirección", "direccion", "ciudad", "residencia", "parroquia", "estado", "municipio"]):
        return "fas fa-map-marker-alt"
    if any(k in lbl for k in ["correo", "email"]):
        return "fas fa-envelope"
    if any(k in lbl for k in ["teléfono", "telefono"]):
        return "fas fa-phone"
    return "fas fa-info-circle"

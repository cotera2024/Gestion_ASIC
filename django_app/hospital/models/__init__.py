from hospital.models.validadores import (  # noqa: F401
    validar_archivo_comentario,
    validar_cedula,
    validar_nombre_apellido,
    validar_peso_archivo,
    validar_telefono,
)
from hospital.models.ajustes import (  # noqa: F401
    ClientSettings,
    ConfiguracionPlantel,
    PerfilSeguridadUsuario,
    PreferenciasUsuario,
)
from hospital.models.notificaciones import (  # noqa: F401
    ConfiguracionNotificaciones,
    Notificacion,
)
from hospital.models.personal import (  # noqa: F401
    Cargo,
    Funciones,
    GradoInstruccion,
    Trabajador,
)
from hospital.models.planillas import (  # noqa: F401
    Carpeta,
    PlanillaDinamica,
    RespuestaPlanilla,
)
from hospital.models.noticias import (  # noqa: F401
    ArchivoNoticia,
    Comentario,
    ImagenNoticia,
    Noticia,
    Reaccion,
    Respuesta,
)
from hospital.models.biblioteca import (  # noqa: F401
    CategoriaDocumento,
    Documento,
)
from hospital.models.seguridad import (  # noqa: F401
    RegistroSeguridad,
)
from hospital.models.expedientes.base import (  # noqa: F401
    ArchivoAdicional,
    Expediente,
)
from hospital.models.expedientes.identidad import (  # noqa: F401
    CarnetPatria,
    DocumentoIdentidad,
    SituacionMilitar,
)
from hospital.models.expedientes.residencia_familia import (  # noqa: F401
    CargaFamiliar,
    DotacionSocial,
    Residencia,
)
from hospital.models.expedientes.laboral import (  # noqa: F401
    DatosAdministrativos,
    DatosBancarios,
    ExperienciaLaboral,
    HistorialPagos,
    SeguridadSocial,
)
from hospital.models.expedientes.formacion import (  # noqa: F401
    Capacitacion,
    EstatusLegalProfesional,
    InfoAcademica,
)
from hospital.models.expedientes.salud import (  # noqa: F401
    BioseguridadSalud,
    SaludPerfil,
)
from hospital.models.expedientes.otros import (  # noqa: F401
    CategoriaPersonalizada,
    DeclaracionPatrimonio,
)

# Esquema de base de datos

Modelos en `django_app/hospital/models/` (42 de dominio + `auth.User`).

## Diagramas ER

### Personal y expedientes

```mermaid
erDiagram
    GradoInstruccion }o--o{ Cargo : "grado"
    Cargo }o--o{ Funciones : "cargo"
    GradoInstruccion ||--o{ Trabajador : "grado_instruccion"
    Cargo ||--o{ Trabajador : "cargo"
    Funciones ||--o{ Trabajador : "funciones"

    Trabajador ||--o{ Expediente : "expedientes"

    Expediente ||--o| DocumentoIdentidad : "identidad"
    Expediente ||--o| CarnetPatria : "carnet_patria"
    Expediente ||--o| SituacionMilitar : "militar"
    Expediente ||--o| Residencia : "residencia"
    Expediente ||--o| DotacionSocial : "dotacion_social"
    Expediente ||--o| DatosBancarios : "banco"
    Expediente ||--o| HistorialPagos : "recibo_pago"
    Expediente ||--o| DatosAdministrativos : "administrativo"
    Expediente ||--o| SeguridadSocial : "seguridad_social"
    Expediente ||--o| EstatusLegalProfesional : "legal_profesional"
    Expediente ||--o| SaludPerfil : "salud"
    Expediente ||--o| BioseguridadSalud : "bioseguridad"
    Expediente ||--o| DeclaracionPatrimonio : "declaracion_patrimonio"
    Expediente ||--o| CategoriaPersonalizada : "personalizado"

    Expediente ||--o{ ArchivoAdicional : "archivos_adicionales"
    Expediente ||--o{ InfoAcademica : "academica"
    Expediente ||--o{ Capacitacion : "capacitacion"
    Expediente ||--o{ ExperienciaLaboral : "experiencia"
    Expediente ||--o{ CargaFamiliar : "cargas_familiares"
```

### Planillas, biblioteca, noticias, ajustes y seguridad

```mermaid
erDiagram
    Carpeta ||--o{ PlanillaDinamica : "planillas"
    PlanillaDinamica ||--o{ RespuestaPlanilla : "respuestas"
    PlanillaDinamica ||--o{ Noticia : "noticias_vinculadas"

    Noticia ||--o{ ImagenNoticia : "imagenes"
    Noticia ||--o{ ArchivoNoticia : "archivos"
    Noticia ||--o{ Comentario : "comentarios"
    Comentario ||--o{ Respuesta : "respuestas"
    Noticia ||--o{ Reaccion : "reacciones"

    CategoriaDocumento ||--o{ Documento : "documentos"
    User ||--o{ Documento : "autor"

    User ||--o| ClientSettings : "client_settings"
    User ||--o| PerfilSeguridadUsuario : "perfil_seguridad"
    User ||--o| PreferenciasUsuario : "preferencias"
    User ||--o{ RegistroSeguridad : "registros_seguridad"
```

Sin FK a otros modelos: `ConfiguracionPlantel`, `ConfiguracionNotificaciones`, `Notificacion`.

## Cifrado de campos

Implementación en `hospital/nucleo/cifrado.py` y `hospital/nucleo/campos_cifrados.py`.

- `campo_cifrado()` y `fecha_cifrada()`: Fernet con `CRYPTO_KEY`, columna física `<campo>_encrypted`.
- Búsquedas exactas en `Trabajador`: HMAC-SHA256 con `SECRET_KEY` (`calcular_hash_busqueda()`) en `_cedula_hash`, `_codigo_carnet_hash` y `_serial_carnet_hash`. `Trabajador.objects.filter(cedula=...)` no devuelve resultados.

## Modelos por archivo

### `models/personal.py`

| Modelo | Campos clave | Índices / checks |
| :--- | :--- | :--- |
| `GradoInstruccion` | `nombre` (unique) | index en `nombre` |
| `Cargo` | `nombre` (unique), `grado` (M2M `GradoInstruccion`), `sueldo` (12,2 nullable) | `chk_cargo_sueldo_no_negativo` |
| `Funciones` | `descripcion` (unique), `cargo` (M2M `Cargo`) | index en `descripcion` |
| `Trabajador` | `sexo` (`M`/`F`), `fecha_nacimiento`, `edad`, `grado_instruccion`, `cargo`, `funciones`, `codigo`, `fecha_ingreso`, `años_servicio`, `fecha_egreso`, `estatus`, `ubicacion_fisica`, `dependencia`, `centro_votacion`, `tipo_personal`, `perfil_completo`, `porcentaje_datos`, `campos_faltantes` (JSON). Cifrados: `nombres`, `apellidos`, `cedula`, `direccion`, `telefono`, `correo`, `motivo_egreso`, `serial_carnet`, `codigo_carnet`. Hashes: `_cedula_hash`, `_codigo_carnet_hash`, `_serial_carnet_hash`. | Compuesto `(estatus, fecha_ingreso)`. Checks: `edad` 0..120, `años_servicio` 0..80, `sexo`, `tipo_personal` (`obrero`, `empleado`, `alto nivel`), `estatus` (`activo`, `egresado`, `fallecido`, `jubilado`, `reposo`, `incapacitado`, `suspendido`), `porcentaje_datos` 0..100. |

### `models/expedientes/`

`Expediente` (`base.py`): FK `trabajador` (`CASCADE`), `categoria` (index, 18 opciones, `chk_expediente_categoria`), `anotacion`, `fecha_subida`.

Asterisco (`*`) = campo cifrado.

| Archivo | Modelo | Relación | Campos |
| :--- | :--- | :--- | :--- |
| `base.py` | `ArchivoAdicional` | FK (`archivos_adicionales`) | `archivo`, `nombre_original`, `tipo_mime`, `tamano_kb` (>= 0), `fecha_carga` |
| `identidad.py` | `DocumentoIdentidad` | 1:1 (`identidad`) | `tipo_documento`, `numero*`, `fecha_vencimiento*`, `archivo_anverso`, `archivo_reverso` |
| `identidad.py` | `CarnetPatria` | 1:1 (`carnet_patria`) | `codigo*`, `serial*`, `imagen_anverso`, `imagen_reverso` |
| `identidad.py` | `SituacionMilitar` | 1:1 (`militar`) | `numero_inscripcion*`, `circunscripcion*` |
| `residencia_familia.py` | `Residencia` | 1:1 (`residencia`) | `direccion*`, `municipio*`, `estado*`, `parroquia*`, `telefono*` |
| `residencia_familia.py` | `CargaFamiliar` | FK (`cargas_familiares`) | `nombres*`, `cedula*`, `fecha_nacimiento*`, `parentesco`, `especificar_parentesco*` |
| `residencia_familia.py` | `DotacionSocial` | 1:1 (`dotacion_social`) | `comite_salud*`, `consejo_comunal*`, `pertenece_movimiento*`, `talla_camisa*`, `talla_pantalon*`, `talla_calzado*`, `talla_gorra*` |
| `laboral.py` | `DatosBancarios` | 1:1 (`banco`) | `banco`, `especificar_banco*`, `numero_cuenta*`, `tipo_cuenta` (`ahorro`/`corriente`) |
| `laboral.py` | `HistorialPagos` | 1:1 (`recibo_pago`) | `anio` (2000..2100), `mes` (1..12), `tipo_pago*` |
| `laboral.py` | `ExperienciaLaboral` | FK (`experiencia`) | `empresa*`, `cargo*`, `fecha_inicio*`, `fecha_fin*` |
| `laboral.py` | `DatosAdministrativos` | 1:1 (`administrativo`) | `tiene_fp020`, `tiene_djp`, `fecha_toma_posesion*` |
| `laboral.py` | `SeguridadSocial` | 1:1 (`seguridad_social`) | `numero_ivss*`, `fecha_afiliacion*` |
| `formacion.py` | `InfoAcademica` | FK (`academica`) | `institucion*`, `titulo_obtenido*`, `fecha_graduacion*` |
| `formacion.py` | `EstatusLegalProfesional` | 1:1 (`legal_profesional`) | `matricula_mpps*`, `colegio_profesional*`, `nro_colegiado*`, `cumple_articulo_8`, `fecha_carta_conducta*`, `codigo_antecedentes*` |
| `formacion.py` | `Capacitacion` | FK (`capacitacion`) | `nombre_actividad*`, `institucion*`, `horas_academicas` (0..10000 o null), `fecha_realizacion*` |
| `salud.py` | `SaludPerfil` | 1:1 (`salud`) | `tipo_sangre*`, `alergias*`, `patologias_cronicas*`, `vacuna_tarjeta_anverso`, `vacuna_tarjeta_reverso`, `apto_psicologico` |
| `salud.py` | `BioseguridadSalud` | 1:1 (`bioseguridad`) | `tipo_documento`, `especificar_tipo*`, `institucion_emisora*`, `nro_registro*`, `fecha_emision*`, `fecha_vencimiento*`, `apto_laboral` |
| `otros.py` | `DeclaracionPatrimonio` | 1:1 (`declaracion_patrimonio`) | `tipo_declaracion`, `nro_certificado_cgr*`, `fecha_declaracion*`, `ejercicio_fiscal*`, `organismo_adscrito*` |
| `otros.py` | `CategoriaPersonalizada` | 1:1 (`personalizado`) | `nombre_categoria*`, `descripcion*`, `incluir_detalles_formales`, `entidad_emisora*`, `nro_control_oficio*`, `fecha_emision*`, `fecha_vencimiento*` |

### `models/planillas.py` y `models/biblioteca.py`

- `Carpeta`: `nombre`, `descripcion`, `icono`, `fecha_creacion`, `en_papelera` (index)
- `PlanillaDinamica`: `nombre`, `campos` (JSON), `fecha_creacion`, `carpeta` (FK `SET_NULL`), `en_papelera` (index)
- `RespuestaPlanilla`: `planilla` (FK `CASCADE`, index), `datos` (JSON), `fecha_respuesta` (index)
- `CategoriaDocumento`: `nombre`, `icono`, `descripcion`, `activa` (index), `en_papelera` (index), `fecha_creacion`
- `Documento`: `categoria` (FK `SET_NULL`), `titulo`, `contenido`, `archivo_adjunto` (`documentos/`), `autor` (FK `User`, `SET_NULL`), `en_papelera` (index), `fecha_creacion`, `fecha_actualizacion`

### `models/noticias.py`

| Modelo | Campos | Índices / checks |
| :--- | :--- | :--- |
| `Noticia` | `titulo`, `contenido`, `fecha_publicacion`, `activo`, `planilla_asociada` (FK `SET_NULL`) | `noticia_activo_fecha_idx` (`activo`, `fecha_publicacion`) |
| `ImagenNoticia` | `noticia` (FK `CASCADE`), `imagen` (`imagenes_noticias/%Y/%m/`) | - |
| `ArchivoNoticia` | `noticia` (FK `CASCADE`), `archivo` (`archivos_noticias/%Y/%m/`) | - |
| `Comentario` | `noticia` (FK `CASCADE`), `nombre`, `contenido`, `archivo`, `creado` | `comentario_noticia_creado_idx` (`noticia`, `creado`) |
| `Respuesta` | `comentario` (FK `CASCADE`), `nombre`, `contenido`, `archivo`, `creado` | `respuesta_coment_creado_idx` (`comentario`, `creado`) |
| `Reaccion` | `noticia` (FK `CASCADE`), `session_id`, `tipo`, `fecha` | `unique_together` (`noticia`, `session_id`), `reaccion_noticia_tipo_idx`, `chk_reaccion_tipo` (`like`, `love`, `haha`, `wow`, `sad`, `angry`) |

### `models/notificaciones.py`, `models/ajustes.py` y `models/seguridad.py`

- `ConfiguracionNotificaciones`: flags y frecuencias para jubilación (`cada_dias` 1..365, edades 18..100, anticipación 1..24 meses), reposo, suspendidos, cumpleaños, respaldos, seguridad y `ultima_revision`.
- `Notificacion`: `titulo`, `mensaje`, `tipo` (index, `chk_notificacion_tipo`: `jubilacion`, `reposo`, `suspendidos`, `cumpleanos`, `backup`, `seguridad`, `otro`), `fecha_creacion` (index), `leido` (index), `detalle_ids` (JSON).
- `ClientSettings`: 1:1 `User`, `api_key_encrypted`, `endpoint` (default Groq), `ia_model` (default `llama-3.3-70b-versatile`), `smtp_email`, `smtp_password_encrypted`, `receiving_users` (JSON), `updated_at`.
- `PerfilSeguridadUsuario`: 1:1 `User`, `pregunta_1`, `respuesta_1_hash`, `pregunta_2`, `respuesta_2_hash`, `recovery_key_hash`, `recovery_key_created_at`, `updated_at`.
- `ConfiguracionPlantel`: datos institucionales, firmas (`director_*`, `talento_*`), `logo_izq`/`centro`/`der`, `sello`, `foto_plantel`, `pie_texto`, `sueldo` (`chk_plantel_sueldo_no_negativo`).
- `PreferenciasUsuario`: 1:1 `User`, `modo`, `paleta`, `distribucion`, `distribucion_movil`, `esquinas`, `escala_texto`, `alto_contraste`, `pantalla_inicio`, `sonido`, `reducir_animaciones`, `fondo`, `fondo_movil`.
- `RegistroSeguridad`: `fecha_hora`, `usuario` (FK `User` `SET_NULL`), `usuario_str`, `ip_address`, `user_agent`, `modulo` (`auth`, `personal`, `expedientes`, `bunker`, `sistema`, `amenaza`), `severidad` (`INFO`, `WARNING`, `CRITICAL`), `accion`, `descripcion`, `detalles` (JSON). Índices: `['-fecha_hora', 'severidad']`, `['modulo', '-fecha_hora']`.

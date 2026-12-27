# Módulos de `django_app/hospital/`

| Módulo | Ruta | Qué hace |
| :--- | :--- | :--- |
| Acceso y recuperación | `views/acceso/`, `urls/acceso.py` | Login con bloqueo por intentos, cambio de clave y recuperación sin correo con llave `.key` (`ASIC-SEC-V2`) o preguntas de seguridad. |
| Personal y listados | `views/personal/`, `models/personal.py` | CRUD de trabajadores con 7 estatus (`activo`, `reposo`, `incapacitado`, `jubilado`, `egresado`, `fallecido`, `suspendido`), buscador sobre caché cifrada, vCard y Excel (`XlsxWriter`). |
| Expedientes | `views/expedientes/`, `models/expedientes/` | Categorías documentales por trabajador, compresión PDF sin pérdida (`PyMuPDF`), validación de archivos y descarga individual o en ZIP. |
| Constancias | `views/constancias/`, `servicios/constancias/pdf_reportlab.py` | Trabajo, aceptación y ubicación física en ReportLab (respaldo `xhtml2pdf` bajo `SEMAFORO_PDF`). Portal público (`/publico/`) solo para `activo` o `reposo`. |
| Planillas dinámicas | `views/planillas/`, `models/planillas.py` | Formularios con carpetas, duplicación, importación Excel (`openpyxl`/`xlrd`) y exportación de respuestas a `.xlsx`. |
| Biblioteca documental | `views/biblioteca/`, `models/biblioteca.py` | Documentos internos en carpetas, vista previa PDF, imágenes validadas y descarga a Word. |
| Noticias y portal público | `views/noticias/`, `views/publico/` | Avisos/encuestas con reacciones y comentarios, portada del centro y `/app/` para bajar APK y conectores PC. |
| Notificaciones | `views/notificaciones/`, `models/notificaciones.py` | Alertas de reposos largos, jubilaciones próximas, cumpleaños, respaldos y seguridad. |
| Reportes | `views/reportes/` | Gráficas, exportaciones masivas y proxy de mapas (solo con internet activo). |
| Asistente IA | `views/asistente/`, `/consultas-ia/` | Solo `ADMIN`. Soporta Gemini, Anthropic, APIs tipo OpenAI (DeepSeek, Groq) y Ollama local (`:11434`). Escrituras en BD piden confirmación por botón. |
| Correo | `views/correo/`, `servicios/correo/` | Envíos manuales y automáticos por `SMTP_SSL`, con cooldown tras fallos. |
| Ajustes | `views/ajustes/`, `models/ajustes.py` | Datos del plantel, catálogos (cargos, grados, funciones), apariencia, supervisores y servicios externos. |
| Seguridad | `views/seguridad/`, `servicios/seguridad/` | Bitácora `RegistroSeguridad`, desbloqueo de IPs/cuentas y exportación a Excel. |
| Respaldos | `views/respaldos/`, `servicios/respaldos/` | Copias cifradas y firmadas (locales, automáticas y Google Drive), solo `ADMIN` desde la PC servidor. Ver [MANUAL_RESTAURACION_SISTEMA.md](MANUAL_RESTAURACION_SISTEMA.md). |

## Galería de pantallas

Las capturas de escritorio (`1440 px`, WebP) y las vistas móviles están en `docs/capturas/` y `docs/capturas_mobile/`. Despliega cada módulo para ver sus pantallas.

<details>
<summary><b>Acceso y recuperación</b></summary>

| Inicio de sesión | Cambiar contraseña | Recuperar con llave `.key` | Preguntas de seguridad |
| :---: | :---: | :---: | :---: |
| ![Login](../capturas/acceso/login.webp) | ![Cambiar clave](../capturas/acceso/cambiar_clave.webp) | ![Recuperar por llave](../capturas/acceso/recuperar_llave.webp) | ![Recuperar por preguntas](../capturas/acceso/recuperar_preguntas.webp) |

</details>

<details>
<summary><b>Personal y listados (7 estatus)</b></summary>

| Activos | Registrar trabajador |
| :---: | :---: |
| ![Activos](../capturas/personal/listar_activos.webp) | ![Registrar](../capturas/personal/registrar_trabajador.webp) |

| Reposos | Incapacitados | Jubilados |
| :---: | :---: | :---: |
| ![Reposos](../capturas/personal/reposos.webp) | ![Incapacitados](../capturas/personal/incapacitados.webp) | ![Jubilados](../capturas/personal/jubilados.webp) |

| Egresados | Suspendidos | Fallecidos |
| :---: | :---: | :---: |
| ![Egresados](../capturas/personal/egresados.webp) | ![Suspendidos](../capturas/personal/suspendidos.webp) | ![Fallecidos](../capturas/personal/fallecidos.webp) |

</details>

<details>
<summary><b>Constancias (internas y portal público)</b></summary>

| Centro de emisión | Constancia de trabajo | Aceptación | Ubicación / Artículo |
| :---: | :---: | :---: | :---: |
| ![Submenú constancias](../capturas/constancias/submenu.webp) | ![Constancia trabajo](../capturas/constancias/constancia_trabajo.webp) | ![Constancia aceptación](../capturas/constancias/constancia_aceptacion.webp) | ![Constancia artículo](../capturas/constancias/constancia_articulo.webp) |

Portal público (`/publico/`):

| Constancia de trabajo | Aceptación | Ubicación física |
| :---: | :---: | :---: |
| ![Público trabajo](../capturas/publico/constancia_trabajo.webp) | ![Público aceptación](../capturas/publico/constancia_aceptacion.webp) | ![Público ubicación](../capturas/publico/constancia_ubicacion.webp) |

</details>

<details>
<summary><b>Planillas dinámicas</b></summary>

| Biblioteca de planillas | Formatos | Constructor |
| :---: | :---: | :---: |
| ![Planillas completas](../capturas/planillas/planillas_completas.webp) | ![Listar planillas](../capturas/planillas/listar_planillas.webp) | ![Crear planilla](../capturas/planillas/crear_planilla.webp) |

| Usar planilla | Respuestas guardadas |
| :---: | :---: |
| ![Usar planilla](../capturas/planillas/usar_planilla.webp) | ![Respuestas](../capturas/planillas/respuestas.webp) |

</details>

<details>
<summary><b>Biblioteca documental</b></summary>

| Biblioteca | Nuevo documento |
| :---: | :---: |
| ![Biblioteca](../capturas/biblioteca/biblioteca.webp) | ![Crear documento](../capturas/biblioteca/crear_documento.webp) |

</details>

<details>
<summary><b>Noticias y portal público</b></summary>

| Portal de noticias | Administración de noticias | Nueva noticia |
| :---: | :---: | :---: |
| ![Portal noticias](../capturas/noticias/portal_noticias.webp) | ![Admin noticias](../capturas/noticias/admin_noticias.webp) | ![Crear noticia](../capturas/noticias/crear_noticia.webp) |

| Descarga app y conectores (`/app/`) | Contacto (`/contacto/`) |
| :---: | :---: |
| ![Descarga app](../capturas/publico/descarga_app.webp) | ![Contacto](../capturas/publico/contacto.webp) |

</details>

<details>
<summary><b>Notificaciones, reportes y asistente IA</b></summary>

| Bandeja de notificaciones | Configuración de notificaciones |
| :---: | :---: |
| ![Notificaciones](../capturas/notificaciones/bandeja.webp) | ![Config notificaciones](../capturas/notificaciones/configuracion.webp) |

| Reportes y estadísticas | Asistente IA (`/consultas-ia/`) |
| :---: | :---: |
| ![Reportes](../capturas/reportes/dashboard_reportes.webp) | ![Asistente IA](../capturas/asistente/asistente_ia.webp) |

</details>

<details>
<summary><b>Ajustes, seguridad y respaldos</b></summary>

| Menú de ajustes | Configuración institucional | Estructura y catálogos |
| :---: | :---: | :---: |
| ![Ajustes](../capturas/ajustes/menu_ajustes.webp) | ![Plantel](../capturas/ajustes/configurar_plantel.webp) | ![Catálogos](../capturas/ajustes/catalogos_estructura.webp) |

| Personalización | Panel de supervisores | Crear supervisor |
| :---: | :---: | :---: |
| ![Personalización](../capturas/ajustes/personalizacion.webp) | ![Supervisores](../capturas/ajustes/panel_supervisores.webp) | ![Crear supervisor](../capturas/ajustes/crear_supervisor.webp) |

| Monitor de seguridad | Respaldo local | Respaldo en la nube | Respaldos automáticos |
| :---: | :---: | :---: | :---: |
| ![Seguridad](../capturas/seguridad/monitor_seguridad.webp) | ![Respaldo local](../capturas/respaldos/respaldo_local.webp) | ![Respaldo nube](../capturas/respaldos/respaldo_nube.webp) | ![Monitor respaldos](../capturas/respaldos/monitor_respaldos.webp) |

</details>

> **Pendientes por capturar:** *Expedientes* (`/expedientes/trabajador/<id>/`, requiere al menos un trabajador cargado) y *Correo* (`/gmail/`, requiere SMTP configurado en Ajustes).

# Sistema ASIC

Aplicación web en Django para llevar personal, expedientes digitales, constancias, planillas, biblioteca documental, reportes y respaldos cifrados en centros de salud (ASIC / CDI). Pensada para trabajar sin internet y arrancar portable en Linux y Windows.

## Por qué está hecho así

En muchos CDI la nómina y los expedientes siguen en hojas de Excel sueltas y carpetas físicas, corriendo en equipos muy distintos (desde PCs normales hasta laptops Canaima con 2 GB de RAM y disco mecánico) y con cortes eléctricos frecuentes. Por eso ASIC soporta SQLite WAL para una sola PC o MariaDB portable en red local, apoya casi todas las consultas en `DiskCache` sobre disco para sobrevivir apagones sin castigar un HDD, y trae tres perfiles (óptimo, offline y multiusuario en LAN/Wi-Fi con HTTPS local vía Caddy).

Para entrar desde teléfonos u otras PCs sin IP fija en el router incluye una app Android (`cliente_movil/`) y conectores de escritorio (`.exe` y `.deb`) con descubrimiento automático.

## Módulos

- Personal y expedientes (7 estatus laborales, buscador sobre caché cifrada, anexos PDF comprimidos con `PyMuPDF`, exportación Excel).
- Constancias (ReportLab + respaldo `xhtml2pdf`) y portal público validado por cédula y fecha de nacimiento.
- Planillas dinámicas importables desde Excel (`openpyxl`/`xlrd`) y biblioteca documental.
- Noticias, reportes, notificaciones, correo `SMTP_SSL`, asistente IA en `/consultas-ia/` (solo `ADMIN`) y respaldos cifrados/firmados (local o Google Drive).

## Vista previa

![Panel principal de ASIC](docs/capturas/panel/panel_principal.webp)

| Personal | Reportes | Asistente IA |
| :---: | :---: | :---: |
| ![Listado de personal](docs/capturas/personal/listar_activos.webp) | ![Panel de reportes](docs/capturas/reportes/dashboard_reportes.webp) | ![Asistente IA](docs/capturas/asistente/asistente_ia.webp) |

### Versión móvil (`ASIC Móvil`)

Las plantillas móviles (`templates/mobile/`) están diseñadas de forma independiente para teléfonos en red local:

<table>
  <tr>
    <td align="center"><img src="docs/capturas_mobile/panel/panel_principal.webp" alt="Panel móvil" width="210"><br><sub>Panel principal</sub></td>
    <td align="center"><img src="docs/capturas_mobile/constancias/submenu.webp" alt="Constancias móvil" width="210"><br><sub>Centro de documentación</sub></td>
    <td align="center"><img src="docs/capturas_mobile/reportes/dashboard_reportes.webp" alt="Reportes móvil" width="210"><br><sub>Reportes</sub></td>
    <td align="center"><img src="docs/capturas_mobile/asistente/asistente_ia.webp" alt="Asistente IA móvil" width="210"><br><sub>Asistente IA</sub></td>
  </tr>
</table>

## Estructura

```text
ASIC/
├── django_app/
│   ├── asic_core/       # Configuración Django, URLs raíz y red local
│   ├── core_config/     # Arranque, GUI inicial, panel, Waitress, Caddy, BD y baliza UDP
│   ├── hospital/        # App principal
│   ├── templates/       # Plantillas pc/, mobile/ y comun/
│   └── static/          # Estáticos locales, vendor y descargas
├── cliente_movil/       # App Android (Kotlin / Gradle)
├── lanzadores/          # Lanzadores y conectores (.exe / .deb)
├── docs/                # Documentación técnica y operativa
├── HOSPITAL_OFFLINE.sh  # Arranque Linux
├── HOSPITAL_OFFLINE.bat # Arranque Windows
└── empaquetar.py        # Empaquetado portable
```

## Desarrollo local

Requiere Python 3.12.

```bash
# Linux
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install --no-deps -r requirements-drive.txt
cd django_app && python core_config/scripts/setup_first_run.py
python manage.py check && modo_db=sqlite python manage.py test hospital --verbosity=1
```

En Windows (PowerShell):

```powershell
py -3.12 -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install --no-deps -r requirements-drive.txt
cd django_app; python core_config/scripts/setup_first_run.py
python manage.py check; $env:modo_db="sqlite"; python manage.py test hospital --verbosity=1
```

`pydrive2` va con `--no-deps` porque trae un límite desactualizado sobre `pyOpenSSL`; sus dependencias reales ya están en `requirements.txt`.

## Variables de entorno

Se cargan desde `django_app/.env` (o desde `django_app/core_config/data/system_config.json` en modo portable). `setup_first_run.py` genera las claves obligatorias en el primer arranque.

| Variable | Obligatoria | Descripción |
| :--- | :--- | :--- |
| `SECRET_KEY` | Sí | Clave criptográfica de Django y HMAC para hashes de búsqueda. |
| `CRYPTO_KEY` | Sí | Clave Fernet para cifrar datos personales, caché `ASICC2` y respaldos. |
| `modo_db` | No | `sqlite` (monousuario / pruebas) o `mariadb` (multiusuario en LAN). |
| `DB_USER` / `DB_USER_PASSWORD` | En MariaDB | Credenciales de la base de datos local en `127.0.0.1:3307`. |
| `ALLOWED_HOSTS` | No | Hosts adicionales separados por coma (en LAN se detectan automáticamente). |
| `ASIC_DEBUG` | No | `1` solo para desarrollo local; en producción debe omitirse o ser `0`. |
| `ASIC_CENTRALIZADO` | No | `1` cuando corre detrás de Caddy HTTPS (activa cookies `Secure`). |

El detalle completo está en [docs/operaciones/CONFIGURACION_Y_ENTORNO.md](docs/operaciones/CONFIGURACION_Y_ENTORNO.md).

## Arranque

- Linux: `bash HOSPITAL_OFFLINE.sh`
- Windows: `HOSPITAL_OFFLINE.bat` (el antivirus suele escanear los ejecutables portables la primera vez y tarda unos segundos extra)

Si clonas el repo sin el paquete portable, el arranque funciona en **SQLite / monousuario**. Para probar **MariaDB portable + Caddy (HTTPS local)**, descarga manualmente estos binarios (no van en Git):

- `DataBase/`: `mariadb-10.11.16-winx64.zip` (Windows) o `mariadb-12.3.3-linux-systemd-x86_64.tar.gz` (Linux)
- `runtime/caddy/`: `caddy.exe` (Windows) o `caddy` con `chmod +x` (Linux)

Más detalle en [docs/README.md](docs/README.md).

# Arranque, servicios locales y red

Notas de cómo levanta ASIC desde `HOSPITAL_OFFLINE.sh` / `HOSPITAL_OFFLINE.bat` y cómo se porta en la red de un CDI real.

## Del lanzador al servidor arriba

El lanzador busca primero el Python portable (`runtime/python`, `.venv`, `venv` o `pyenv`) y chequea dependencias con `core_config/scripts/leer_config.py`. Luego `diagnostics.py` mide RAM, CPU y GPU.

Si todavía no existe configuración inicial (`leer_config.py listo` falla), abre `config_gui.py` (PyQt5) para escoger perfil y crear `.env`. Con eso listo deja corriendo `panel.py` en la bandeja, y `motor.py` lee `core_config/data/system_config.json` para levantar solo los procesos que hacen falta: `motor_bd.py` (MariaDB), `servidor.py` (Waitress), `motor_caddy.py` (HTTPS) y `baliza_udp.py` (UDP).

## Perfiles: normal vs. óptimo

| Componente | Normal / Multiusuario (LAN) | Óptimo / Monousuario |
| :--- | :--- | :--- |
| BD | MariaDB portable `:3307` (hasta 50 conexiones) | SQLite WAL (`db_optimized.sqlite3`, sin proceso extra) |
| Caché | `DiskCache` (8 shards SQLite WAL) | Igual |
| WSGI | Waitress en `127.0.0.1:8000` (`channel_timeout=600s`, máx. 4 GB) | Igual |
| Proxy HTTPS | Caddy en `:8443` (sin puertos HTTP abiertos en LAN) | No se levanta |
| Baliza UDP | `50505` para descubrimiento Android/PC | No se levanta |

## Notas de red en campo

Sin internet todo lo local funciona igual (`static/vendor/`, sin CDNs): personal, expedientes, planillas, constancias, reportes, respaldo local y seguridad. `ServiciosEnLineaMiddleware` solo frena las rutas externas. Cuando el internet está lento, lo único que se resiente es Google Drive, correo SMTP e IA en la nube (Ollama local ni se entera).

Si el Wi-Fi se cae o cambia de IP, al servidor mismo no le afecta porque todo interno corre por `127.0.0.1`; `motor.py` deja vivo a Caddy y refresca la dirección. En cambio, si el router trae *AP Isolation / Client Isolation*, bloquea UDP `50505` y corta el tráfico entre equipos, así que toca apagarlo o fijar IP (`ip_fija.py`). En ONT V-SOL o routers sencillos conviene cable Ethernet (RJ45) para evitar doble salto Wi-Fi half-duplex.

## Qué se descarga en Caddy, Waitress y Django

En modo centralizado (`ASIC_CENTRALIZADO=1`):

Caddy sirve directo desde disco (`motor_caddy.py`) `/static/vendor/*`, `/static/assets/*` y `/static/static_templates/*` con `Cache-Control: public, max-age=604800, immutable`, y los medios públicos (`/media/imagenes_noticias/*`, `/media/logos/*`, `/media/fondos/*`, etc.) con `max-age=86400`. Todo lo privado sigue pasando por `protected_media_serve`. Además `settings.py` quita `GZipMiddleware` y deja `encode zstd gzip { minimum_length 512 }` en Caddy para no comprimir dos veces.

En Waitress (`servidor.py`), `WAITRESS_THREADS` tiene prioridad; si no se define, usa `4` hilos en modo óptimo o `< 3.5 GB` RAM, `min(8, max(4, núcleos * 2))` entre 3.5 y 6 GB, y `min(16, max(6, núcleos * 2))` desde 6 GB. Aparte, `hospital/nucleo/pdf_concurrencia.py` mete un `threading.Semaphore(2)` para que varias llamadas seguidas a `xhtml2pdf/pisa` no ahoguen al servidor.

En SQL se recortó carga con notificaciones en bloque (`20 -> 7` queries, `-51%` tiempo), `asic_catalogos_vacios_v1` cacheado en `/trabajadores/listar/` (`6 -> 3` queries), `.defer("contenido")` en biblioteca (`-43%` tiempo) y `cached_db` para sesiones.

## Carga en móvil y PC

Los 7 listados y el buscador universal mandan solo campos visibles (~65% menos payload inicial); el detalle completo se pide bajo demanda (`GET /api/trabajadores/detalle/<id>/`) y queda en memoria.

En móvil (`base_admin.html`, `base_publica.html`) se bajó de 33 archivos (754.1 KB) a 22 (526.8 KB), dejando `SweetAlert2` y `control_recursos.js` solo en las vistas que los usan. `inicializarPrefetchTactilMobile` mete `<link rel="prefetch">` en `touchstart`.

`control_recursos.js` redimensiona fondos y fotos comunes en el cliente (`AVIF` -> `WebP` -> `JPEG`) sin tocar expedientes ni formatos médicos (`.dcm`, `.nii`, `.mha`, `.pdf`, `.docx`, `.xlsx`, etc.). Los `xhr.timeout` van en `90 s` normal y `10 min` para expedientes. `fetchJsonResiliente` usa `AbortController` (`6 s` detalle, `10 s` listado completo) con un reintento a los `500 ms`.

## Índices y mediciones reales

En `hospital/models/personal.py`, las búsquedas exactas cifradas pasan por hashes ciegos únicos e indexados (`_cedula_hash`, `_codigo_carnet_hash`, `_serial_carnet_hash`), además de índices B-Tree en estatus, fechas, tipo de personal e índice compuesto `(estatus, fecha_ingreso)`.

Números con MariaDB portable + Waitress (8 hilos, `0` errores):
- 12 dispositivos simultáneos: `36.4 req/s`, `p50 = 282.1 ms`, `287.6 MB` RAM total (`166.5 MB` MariaDB + `121.1 MB` Waitress).
- `/notificaciones/`: `130.8 -> 63.5 ms` (`20 -> 7` queries).
- `/trabajadores/listar/`: `~16.5 ms` (`6 -> 3` queries).
- `/biblioteca/`: `49.3 -> 27.9 ms`.
- Shell móvil (`base_admin.html`): `263.6 KB` comprimidos en frío, `0 KB` en caliente.

En un CDI normal (4-8 GB RAM) eso mueve cómodo 10-20 supervisores en gestión y 50-100 teléfonos/min en noticias o encuestas. En campo suele ahogarse antes un router Wi-Fi casero (>20-30 teléfonos juntos) que Waitress.

## Detalles entre Linux y Windows

- MariaDB (`setup_first_run.py`): en Linux corre `scripts/mariadb-install-db --basedir=.`; en Windows usa `mariadb-install-db.exe --datadir=<ruta>` sin `--basedir` y fuerza `encoding="utf-8"` en `.env` y `system_config.json`.
- Caddy (`motor.py`): en Windows limpia duplicados de `APPDATA` y `LOCALAPPDATA` por capitalización antes de arrancar `caddy.exe`.
- Qt (`config_gui*.py`, `qt_portable.py`): en Windows apaga `WA_TranslucentBackground` en modales por fallos de repintado en DWM y usa `QT_OPENGL=software` si no hay GPU.
- Windows recortados (`diagnostics.py`, `ip_fija.py`): si fallan CIM o `netsh advfirewall` (servicio `MpsSvc` apagado), cae a `psutil`/`netsh` para no frenar el arranque.

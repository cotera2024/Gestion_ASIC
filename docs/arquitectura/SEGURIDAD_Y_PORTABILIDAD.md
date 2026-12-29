# Seguridad y portabilidad

## Capa web (Django)

No se usa `csrf_exempt`, `shell=True`, `eval()`/`exec()` en Python ni SQL crudo (`raw()`/`extra()`). `subprocess.run` siempre recibe listas de argumentos.

En `hospital/middleware/cabeceras_seguridad.py`, la CSP queda en `default-src 'self'`, `object-src 'none'`, `base-uri 'self'`, `form-action 'self'`, `frame-ancestors 'self'`, sin `'unsafe-eval'` (la calculadora del organizador usa `evaluarExpresionSegura`). Además se activan `X_FRAME_OPTIONS = 'SAMEORIGIN'`, `SECURE_CONTENT_TYPE_NOSNIFF = True` y `SECURE_BROWSER_XSS_FILTER = True`.

En las plantillas, el JSON embebido dentro de `<script type="application/json">` pasa por el filtro `json_listo` (`hospital/templatetags/datos_json.py`, que escapa `<`, `>` y `&` a secuencias Unicode) en vez de `|safe`. En el JavaScript de subida de archivos, el nombre elegido por el usuario se inserta con nodos de texto (`textContent` / `createTextNode`) en lugar de `innerHTML`.

Las cookies (`asic_core/settings.py`) van con `HttpOnly`, `SameSite='Lax'`, expiración de 8 h (`SESSION_COOKIE_AGE = 28800`) y cierre al salir del navegador. `Secure` se activa cuando `ASIC_CENTRALIZADO == "1"` (HTTPS vía Caddy); en monousuario local sobre HTTP queda en `False`.

`ALLOWED_HOSTS` arranca en `['127.0.0.1', 'localhost']`. En multiusuario, `HostsDelEquipo` acepta únicamente las IPs activas del servidor y lo declarado en `.env`. `CSRF_TRUSTED_ORIGINS` inicia vacío.

## Roles, contraseñas y auditoría

Permisos en `hospital/decorators.py`:
- `ADMIN` (`admin_protection`): ajustes, supervisores, catálogos, monitor de seguridad, asistente IA, borrados y respaldos.
- `ADMIN` + `solo_pc_protection`: respaldos y restauraciones responden `403` desde móvil.
- `Supervisor` (`group_protection`): panel, listados, búsqueda, expedientes en lectura/exportación, biblioteca, reportes, constancias y correo.
- `/media/` (`protected_media_serve`): públicos solo `imagenes_noticias/`, `archivos_noticias/`, `comentarios_archivos/`, `respuestas_archivos/`, `logos/`, `public/` y `fondos/`. Todo lo demás exige sesión.

Para contraseñas se usa `Argon2ModeradoPasswordHasher` (`hospital/nucleo/hashers.py`: Argon2id `memory_cost=19456` KiB, `time_cost=2`, `parallelism=1`), conservando `PBKDF2`, `BCrypt` y `Scrypt` para migrar hashes viejos.

El login (`views/acceso/sesion.py`) bloquea por IP y usuario al tercer fallo (ventana de 5 min; 15 min de bloqueo para `Supervisor`). En recuperación sin correo (`views/acceso/recuperacion.py`), la llave `.key` (`ASIC-SEC-V2`) va firmada con HMAC-SHA256 sobre `SECRET_KEY`, aplica bloqueo de 15 min tras 5 fallos con llave o 3 con preguntas y compara con `hmac.compare_digest`.

`RegistroSeguridad` registra eventos por módulo y se poda en el mantenimiento diario (`5000` navegación, `20000` operaciones, `5000` seguridad) para no llenar discos pequeños.

## Cifrado en reposo y red local

En base de datos, los campos sensibles se cifran con Fernet (`CRYPTO_KEY`) y las búsquedas exactas usan hashes ciegos HMAC-SHA256 (`SECRET_KEY`). En caché se emplea el formato `ASICC2` (`hospital/cache/cifrada.py`: `orjson` sin `pickle`, `zlib`, `AES-GCM` con clave derivada vía `HKDF-SHA256` y nombre de clave como AAD).

MariaDB escucha únicamente en `127.0.0.1:3307`; el tráfico LAN entra por Caddy en HTTPS (`:8443`). Android valida contra `/asic-certificado.crt` (`ConfianzaServidor.kt`), y tanto la app como los conectores en C rechazan esquemas inseguros, metacaracteres de shell e IPs fuera de RFC 1918 (`10.x`, `192.168.x`, `172.16-31.x`, `127.x`).

Política de firma del APK (`*.jks`, `keystore.properties` fuera de Git y CI): ver [GUIA_COMPILACION_Y_DISTRIBUCION.md](../operaciones/GUIA_COMPILACION_Y_DISTRIBUCION.md).

## Recuperación ante desastres

Antes de pisar la BD al restaurar un `.sql` (`servicios/respaldos/base_datos.py`), se valida `sql_sha` con `hmac.compare_digest`, se carga en `db_temp`, se guarda copia preventiva de la base actual y solo si todo pasa se reemplaza (con rollback ante error).

Si tras un apagón Caddy levanta antes que Django o MariaDB (`502/503/504`), la interfaz muestra espera y reintenta. Si el router cambia la IP por DHCP, los clientes vuelven a descubrir el servidor (UDP `50505` -> barrido TCP `:8443` -> IP manual en Android).

Guardar una copia de `django_app/.env` fuera del servidor es obligatorio: sin `CRYPTO_KEY` no hay forma de descifrar campos Fernet ni respaldos anteriores.

## Protección física vs. portabilidad

| Opción | Qué cubre | Compromiso |
| :--- | :--- | :--- |
| Arranque directo actual | Red, fuerza bruta, MITM, BD/caché cifradas, rollback | Robo físico del disco expone `.env` junto con `DataBase/` |
| `fscrypt` / EFS | Protege `.env` y `DataBase/` sin sesión | Depende del SO host; no viaja al copiar la carpeta |
| LUKS / BitLocker | Todo el disco | Pide clave al arrancar sin TPM |
| USB llave / clave externa | Mantiene `.env` cifrado | Requiere custodia física o ingreso manual |

## Portabilidad

`PROJECT_ROOT`, `DATA_BASE_DIR`, MariaDB portable y `diskcache` son relativos a la carpeta actual; no hay rutas absolutas de desarrollo. Temporales (`.servidor.pid`, logs y caché) se regeneran al arrancar.

Antes de entregar una copia limpia a un centro: confirmar que no queden datos de prueba en `DataBase/` ni credenciales personales de SMTP/Drive en Ajustes, y que `django_app/static/descargas/` tenga `SistemaASIC.apk`, `apk_version.json` y los conectores actualizados.

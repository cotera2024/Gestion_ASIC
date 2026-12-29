# Restauración del sistema (runbook)

## Estructura del respaldo (`.zip` búnker)

Generado por `crear_bunker_hibrido()` en `hospital/servicios/respaldos/bunker.py`:

```text
<respaldo>.zip              # pyzipper WZ_AES (CRYPTO_KEY)
├── vigilante.json          # mode: MASTER | HYBRID, ts, sys, inner_hash (SHA-256), kdf_salt
└── secure_data.zip         # pyzipper WZ_AES (CRYPTO_KEY o clave híbrida)
    ├── backup.sql          # iterdump SQLite o mysqldump MariaDB
    ├── manifest.json       # sql_sha, db_engine, metadatos
    └── media/              # copia de django_app/media/
```

Rutas:
- Respaldos automáticos: `DataBase/backups_automaticos/`
- Config de respaldos: `django_app/core_config/data/system_backup_config.json`
- Claves: `django_app/.env` (`SECRET_KEY`, `CRYPTO_KEY`)

En modo `HYBRID`, `get_hybrid_key()` deriva la llave interna con PBKDF2-HMAC-SHA256 (100 000 iteraciones, `kdf_salt` de 16 bytes en `vigilante.json`). Sigue aceptando respaldos viejos sin `kdf_salt`.

Si falta la `CRYPTO_KEY` original, los campos Fernet de `backup.sql` no descifran. Si cambia `SECRET_KEY`, se rompen `_cedula_hash`, `_codigo_carnet_hash` y `_serial_carnet_hash`.

## Opción 1: Restaurar desde la web

Requiere `ADMIN` en la PC servidor (`solo_pc_protection`; desde móvil devuelve `403`).

1. Entrar como `ADMIN` en el servidor.
2. Abrir `/respaldos/local/` (alias `/backup-restore/`), `/monitor-respaldos/` o `/respaldos/` (Google Drive).
3. Elegir el `.zip` y lanzar la restauración.
4. Si `mode == HYBRID`, meter la clave personalizada.
5. Ver el avance en `/respaldos/progreso/`.

Nota sobre `/respaldos/progreso/` (y su alias `/get_progress/`): al restaurar la base de datos se reemplazan o reinician las tablas de sesión (`django_session`) a mitad del proceso, así que la barra de progreso pierde la sesión de Django antes de llegar al 100 %. Por eso antes aceptaba `?user_id=` sin autenticación, lo que dejaba el estado expuesto a cualquier equipo de la red local. Para cerrarlo sin romper la barra durante un restore, las pantallas de respaldo generan un token HMAC temporal (`TimestampSigner` con `SECRET_KEY`, válido 2 horas) y lo envían como `?token=`; sin ese token ni sesión activa de `ADMIN`, el endpoint devuelve `403`.

Durante el candado `system_backup_lock`, `MantenimientoMiddleware` devuelve `503` (JSON en `/api/`, `/htmx/`, `/ajax/`; pantalla de espera en vistas HTML). Timeouts: `3600 s` manual, `1800 s` automático. Si se va la luz a mitad, `servidor.py` limpia el candado al subir.

`restaurar_base_datos()` (`servicios/respaldos/base_datos.py`) valida `sql_sha` y `db_engine`, importa primero en una BD temporal, guarda respaldo preventivo y hace rollback si algo falla.

| Respaldo local | Respaldos automáticos | Google Drive | Bloqueo desde móvil (`403`) |
| :---: | :---: | :---: | :---: |
| ![Respaldo local](../capturas/respaldos/respaldo_local.webp) | ![Monitor respaldos](../capturas/respaldos/monitor_respaldos.webp) | ![Respaldo nube](../capturas/respaldos/respaldo_nube.webp) | <img src="../capturas_mobile/respaldos/respaldo_local_403.webp" alt="Acceso denegado en móvil" width="140"> |

## Opción 2: Restaurar por consola

### 1. Bajar procesos

Linux:
```bash
pkill -f "core_config/scripts/panel.py"
pkill -f "core_config/scripts/servidor.py"
```

Windows (PowerShell):
```powershell
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "panel\.py|servidor\.py" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
```

### 2. Apuntar al Python del entorno

Desde `ASIC/` (si no hay `runtime/` portable, usa el del venv):
```bash
PY="./runtime/python/bin/python3"
```
```powershell
$PY = ".\runtime\python\python.exe"
```

### 3. Verificar y extraer búnker

```bash
cd django_app
"$PY" manage.py shell -c "
import os
from hospital.servicios.respaldos.bunker import verificar_integridad_bunker, motor_restauracion_bunker
zip_path = r'../DataBase/backups_automaticos/NOMBRE_DEL_RESPALDO.zip'
destino = r'../DataBase/restauracion_temp'
clave = None  # colocar cadena si mode == 'HYBRID'
os.makedirs(destino, exist_ok=True)
print(verificar_integridad_bunker(zip_path, custom_pwd=clave))
motor_restauracion_bunker(zip_path, destino, custom_pwd=clave)
"
```

### 4. Cargar BD y copiar `media/`

```bash
"$PY" manage.py shell -c "
import os, shutil
from hospital.nucleo.json_rapido import cargar_json_archivo
from hospital.servicios.respaldos.base_datos import restaurar_base_datos
from hospital.servicios.respaldos.entorno import MEDIA_DIR

destino = r'../DataBase/restauracion_temp'
with open(os.path.join(destino, 'manifest.json'), 'r', encoding='utf-8') as f:
    man = cargar_json_archivo(f)

restaurar_base_datos(os.path.join(destino, 'backup.sql'), destino, man_info=man)

media_src = os.path.join(destino, 'media')
if os.path.isdir(media_src):
    if os.path.isdir(MEDIA_DIR):
        shutil.rmtree(MEDIA_DIR)
    shutil.copytree(media_src, MEDIA_DIR)
"
```

### 5. Limpiar caché, quitar candado y re-auditar

```bash
"$PY" manage.py shell -c "
from django.core.cache import cache
from hospital.models import Trabajador
from hospital.servicios.expedientes.integridad import auditar_integridad_trabajador
from hospital.servicios.personal.listados import invalidar_todos_los_listados

cache.clear()
cache.delete('system_backup_lock')
invalidar_todos_los_listados()
for t in Trabajador.objects.all():
    auditar_integridad_trabajador(t, guardar=True)
"
```

### 6. Comprobación al terminar

- [ ] Borrar `DataBase/restauracion_temp/`.
- [ ] Arrancar con `bash HOSPITAL_OFFLINE.sh` o `HOSPITAL_OFFLINE.bat`.
- [ ] Correr `"$PY" manage.py check` en `django_app/`.
- [ ] Confirmar que `/trabajadores/listar/` muestre nombres y cédulas legibles.
- [ ] Abrir `/expedientes/trabajador/<id>/` y probar adjuntos.
- [ ] Darle un ojo a `/monitor-seguridad/`.

## Fallos comunes

- `Contraseña errónea` / requiere contraseña → clave `HYBRID` mala o `CRYPTO_KEY` distinta a la del backup.
- `Incompatibilidad de motor de base de datos` → backup SQLite sobre MariaDB o al revés. Igualar `modo_db` primero.
- `database is locked` → quedó algún proceso agarrando `db_optimized.sqlite3`. En Linux: `lsof DataBase/db_optimized.sqlite3` o `fuser DataBase/db_optimized.sqlite3`.
- Datos personales vacíos o basura → `CRYPTO_KEY` no es la original. Restaurar el `.env` que correspondía.
- Pegado en `503` → quedó `system_backup_lock`. Reiniciar servidor o correr `cache.delete('system_backup_lock')`.
- Error de `mysqldump`/`mysql` → revisar que MariaDB portable esté arriba y existan los binarios en `DataBase/mariadb_portable/bin/`.

## Notas sobre Google Drive (`/respaldos/`)

Código en `views/respaldos/nube.py`, `servicios/respaldos/drive.py` y `servicios/respaldos/tareas_nube.py`. Todo exige `@login_required`.

- Credenciales OAuth en `django_app/drive_auth/secure_vault.zip` (AES vía `pyzipper`, candado `drive_vault_lock`).
- Filtro fijo: `(title contains 'ASIC_' and title contains '.zip') and trashed=false`.
- Resumen y cuota cacheados 60 s (`drive_nube_resumen_v1`).
- `check_internet_connection()` prueba `www.googleapis.com:443` y si falla prueba `8.8.8.8:53` (hay redes que tumban DNS externo).
- `restore_worker_cloud` guarda aparte `task_progress_<task_id>` antes del `cache.clear()` para no soltar `404` en la barra de progreso.
- `reautorizar_drive` levanta `LocalWebserverAuth` en `8080`, `8090` o `8095`, así que toca hacerlo en el navegador del servidor. Si se cae el internet subiendo un backup grande, toca repetirlo.

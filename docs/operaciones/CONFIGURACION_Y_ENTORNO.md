# Configuración y variables de entorno

Orden de carga en `django_app/asic_core/settings.py`:
1. `load_dotenv(BASE_DIR / '.env')`
2. `get_config(key, default)`: `os.environ.get(key)` -> fallback en `django_app/core_config/data/system_config.json`
3. Si falta `SECRET_KEY` o `CRYPTO_KEY`, lanza `ValueError` al arrancar.

## Seguridad, claves y red

| Variable | Default | Dónde se lee | Uso |
| :--- | :--- | :--- | :--- |
| `SECRET_KEY` | Obligatoria | `settings.py`, `nucleo/cifrado.py` | Django, firma HMAC de `.key`, hashes ciegos (`_cedula_hash`, etc.) |
| `CRYPTO_KEY` | Obligatoria | `settings.py`, `nucleo/cifrado.py` | Fernet en BD, HKDF para caché `ASICC2`, cifrado de respaldos |
| `ASIC_DEBUG` | `0` | `settings.py` | `DEBUG=True` solo si vale `"1"` |
| `ALLOWED_HOSTS` | `127.0.0.1,localhost` / `HostsDelEquipo` | `settings.py` | Hosts extra separados por coma |
| `CSRF_TRUSTED_ORIGINS` | `[]` | `settings.py` | Orígenes HTTPS externos (ej. túnel) |
| `PROXIES_CONFIABLES` | `""` | `red_local.py` | Proxies autorizados para `X-Forwarded-For` |

## Base de datos

| Variable | Default | Dónde se lee | Uso |
| :--- | :--- | :--- | :--- |
| `modo_db` | `system_config.json` | `settings.py` | `'sqlite'` fuerza SQLite WAL; resto usa MariaDB (salvo `optimizacion` sin `multiusuarios`) |
| `DB_USER` | Requerida en MariaDB | `settings.py`, `setup_first_run.py` | Usuario operativo de `hospital_db` |
| `DB_USER_PASSWORD` | Requerida en MariaDB | `settings.py`, `setup_first_run.py` | Clave del usuario operativo |
| `DB_ROOT_USER` | `'root'` | `servicios/respaldos/base_datos.py` | Usuario para respaldos/restauración MariaDB |
| `DB_PASSWORD_ROOT` / `DB_ROOT_PASSWORD` | `""` | `setup_first_run.py`, `base_datos.py` | Clave root MariaDB |
| `SQLITE_BUSY_TIMEOUT` | `20000` (ms) | `settings.py` | Espera ante bloqueos (se pasa a segundos) |
| `SQLITE_JOURNAL_MODE` | `'WAL'` | `settings.py` | `PRAGMA journal_mode` |
| `SQLITE_CACHE_SIZE_KB` | `'-20000'` | `settings.py` | `PRAGMA cache_size` |
| `SQLITE_MMAP_SIZE_BYTES` | `'268435456'` | `settings.py` | `PRAGMA mmap_size` |
| `SQLITE_TEMP_STORE` | `'2'` | `settings.py` | `PRAGMA temp_store` |
| `SQLITE_SYNCHRONOUS` | `'NORMAL'` | `settings.py` | `PRAGMA synchronous` |

## Caché (`diskcache`)

| Variable | Default | Uso |
| :--- | :--- | :--- |
| `CACHE_SHARDS` | `8` | Shards SQLite en `DataBase/persistent_disk_cache.db/cache_storage_sqlite3` |
| `CACHE_SIZE_LIMIT_MB` | `1024` | Tope LRU en disco |
| `CACHE_MMAP_SIZE_BYTES` | `268435456` | Tamaño `mmap` por shard |
| `CACHE_SQLITE_CACHE_PAGES` | `16000` | Páginas SQLite por shard |

## Perfil y servicios locales

| Variable | Default | Dónde se lee | Uso |
| :--- | :--- | :--- | :--- |
| `online` | `'enabled'` | `settings.py` | `ASIC_ONLINE` (`ServiciosEnLineaMiddleware`) |
| `multiusuarios` | `'enabled'` | `settings.py` | `ASIC_MULTIUSER` |
| `optimizacion` | `'disabled'` | `settings.py` | `ASIC_OPTIMIZED` |
| `graficos` | `'enabled'` | `settings.py` | Combinado con `GPU_ENABLED` y `not ASIC_OPTIMIZED` -> `ASIC_GPU_SUPPORT` |
| `GPU_ENABLED` | `'true'` | `settings.py` | Aceleración gráfica fuera de modo óptimo |
| `sistema_operativo` | `OS_NAME` / `'Unknown Linux'` | `settings.py` | `ASIC_OS_DETECTED` |
| `ASIC_CENTRALIZADO` | No definida | `settings.py`, `servidor.py` | En `"1"`: cookies `Secure`, quita `GZipMiddleware`, confía en `127.0.0.1` |
| `ASIC_SERVIDOR` | Seteada por `servidor.py` | `servidor.py`, `hospital/apps.py` | En `"1"`: arranca `APScheduler` |
| `ASIC_HOST` | `"127.0.0.1"` | `servidor.py` | Interfaz de Waitress |
| `ASIC_PUERTO` | `8000` | `motor.py` | Puerto interno Waitress |
| `ASIC_PUERTO_HTTPS` | `8443` | `motor.py`, `baliza_udp.py` | Puerto HTTPS de Caddy |
| `ASIC_PUERTO_BALIZA` | `50505` | `baliza_udp.py` | Puerto UDP de descubrimiento |
| `ASIC_MODO_OPTIMO` | No definida | `servidor.py` | Fuerza 4 hilos en Waitress |
| `WAITRESS_THREADS` | Automático | `servidor.py` | Sobrescribe hilos de Waitress |
| `ASIC_LOG_ARCHIVO` | No definida | `servidor.py` | Ruta opcional para log rotativo |
| `PYTHONUTF8` | Seteada por `abrir_asic.py` | `abrir_asic.py` | Fuerza UTF-8 en lanzamientos GUI |

## Archivos de configuración en disco

- `django_app/core_config/data/system_config.json` (no versionado): `online`, `multiusuarios`, `optimizacion`, `graficos`, `modo_db`, `sistema_operativo`, `gui_done`, `fecha`.
- `django_app/core_config/data/panel.json` (no versionado): `centralizado`, `firewall_negado`, `ip_fija`, `ip_fija_desactivada`, `ip_fija_interfaz`, `ip_fija_mascara`, `ip_fija_modo`, `ip_fija_no_disponible_en`, `plan_b_descartado_en`.
- `django_app/core_config/data/system_backup_config.json` (no versionado): `enabled`, `destino`, `frecuencia`, `hora_ejecucion`, `retencion_maxima`, `ultimo_respaldo`, `ultimo_estado`, `ultimo_motivo`, `notificaciones_activas`.
- `django_app/core_config/data/plantel_identidad.json`: copia pública actualizada por `signals/pantalla.py` para que `baliza_udp.py` responda sin consultar BD.
- `django_app/settings.yaml`: config OAuth2 de `pydrive2` (`drive_auth/client_secrets.json` y `drive_auth/credentials.json`).

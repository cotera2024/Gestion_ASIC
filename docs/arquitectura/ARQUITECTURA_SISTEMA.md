# Arquitectura general y ciclo de arranque

Armé ASIC pensando en cómo trabajan de verdad los CDI en Venezuela: equipos muy variados (sin obligar a ningún centro a comprar hardware nuevo), discos mecánicos (HDD), apagones seguidos y redes sin internet. Por eso dejé tres perfiles —modo óptimo, modo sin internet y modo completo—, pero con la base preparada para subirla a la nube más adelante sin tener que reescribir la app.

## Cómo arranca

Los lanzadores `HOSPITAL_OFFLINE.sh` (Linux) y `HOSPITAL_OFFLINE.bat` (Windows) preparan el entorno y abren el panel de control. Desde ahí, `django_app/core_config/scripts/motor.py` levanta y vigila los procesos.

```mermaid
flowchart TD
    Inicio["HOSPITAL_OFFLINE.sh / HOSPITAL_OFFLINE.bat"] --> Py["Detectar Python (runtime/python, .venv, venv o sistema)"]
    Py --> Dep["Validar dependencias (leer_config.py dependencias)"]
    Dep --> Diag["Diagnóstico de hardware (diagnostics.py)"]
    Diag --> Listo{"¿Configuración inicial lista?"}
    Listo -- No --> Gui["Asistente inicial PyQt5 (config_gui.py)"]
    Gui --> Listo
    Listo -- Sí --> Panel["Abrir panel (panel.py)"]
    Panel --> Motor["Orquestador (motor.py)"]
    Motor --> BD["MariaDB portable (si aplica, motor_bd.py)"]
    Motor --> App["Servidor Waitress (servidor.py, puerto 8000)"]
    Motor --> Caddy["Proxy HTTPS Caddy (si centralizado, puerto 8443)"]
    Motor --> Baliza["Baliza UDP (baliza_udp.py, puerto 50505)"]
```

En vez de mantener Gunicorn en Linux y Waitress en Windows, uso Waitress en los dos. En un centro de unos 500 trabajadores la diferencia es mínima y me quito de encima incompatibilidades entre sistemas operativos.

Al frente puse Caddy para el HTTPS y los estáticos. Como en una LAN no hay dominio público, Caddy genera el certificado local y sirve directo los estáticos y medios públicos para no gastar hilos de Waitress; todo lo privado sigue pasando por Django.

Cuando `servidor.py` levanta, define `ASIC_SERVIDOR=1` antes de cargar WSGI (así se prende el planificador en `hospital/apps.py`), limpia cualquier `system_backup_lock` que haya quedado colgado y calcula los hilos según RAM y núcleos. Si quieres revisar los detalles de red y puertos, están en [ARRANQUE_Y_RED_LOCAL.md](ARRANQUE_Y_RED_LOCAL.md).

## Base de datos dual

`asic_core/settings.py` exige `SECRET_KEY` y `CRYPTO_KEY` para arrancar. El motor se escoge según `modo_db` en `core_config/data/system_config.json` y las banderas `ASIC_OPTIMIZED` / `ASIC_MULTIUSER`.

En modo óptimo o monousuario uso SQLite WAL (`DataBase/db_optimized.sqlite3`): gasta poca RAM, no mete un proceso extra y aguanta bien los cortes de luz cuando trabaja una sola PC. Cuando toca multiusuario en LAN o Wi-Fi, paso a MariaDB portable (`hospital_db` en `127.0.0.1:3307`, o socket `/tmp/mysql_asic_<usuario>.sock` en Linux).

| Aspecto | SQLite | MariaDB portable |
| :--- | :--- | :--- |
| Backend | `sqlite3` | `mysql` (`PyMySQL`) |
| `CONN_MAX_AGE` | `0` | `60` (óptimo) o `600` |
| Health check | N/A | `CONN_HEALTH_CHECKS=True` |
| Opciones | `timeout` desde `SQLITE_BUSY_TIMEOUT` (20000 ms) | `STRICT_TRANS_TABLES`, `utf8mb4`, `connect_timeout=15` |

En SQLite aprovecho la señal `connection_created` para aplicar los `PRAGMA`s de rendimiento y durabilidad (`journal_mode=WAL`, `cache_size=-20000`, `mmap_size=268435456`, `temp_store=2`, `synchronous=NORMAL`). Los valores configurables los dejé en [CONFIGURACION_Y_ENTORNO.md](../operaciones/CONFIGURACION_Y_ENTORNO.md).

## Caché en disco y caché cifrada

En equipos con HDD, lo lento casi nunca es Python sino despertar la base de datos en cada clic. Como en un CDI se consulta mucho más de lo que se edita, apoyo casi todo en `diskcache` sobre disco: evité usar RAM porque ante un apagón no quería perder la caché ni reconstruirla en cada reinicio.

`CACHES['default']` usa `CacheDeConexionAbierta` (`hospital/cache/persistente.py`), que mantiene abierta la conexión entre peticiones en `DataBase/persistent_disk_cache.db/cache_storage_sqlite3` (8 shards SQLite en modo WAL, tope de 1 GB LRU). En pruebas (`'test' in sys.argv`) cambia solo a `LocMemCache`.

Para los datos sensibles armé `hospital/cache/cifrada.py` con el formato `ASICC2`: serializa con `orjson` (sin `pickle`), comprime con `zlib` y cifra con `AES-GCM` derivando la clave desde `CRYPTO_KEY` vía `HKDF-SHA256`. El detalle del versionado y los `ETag` está en [CACHE_DISKCACHE_Y_VERSIONADO.md](CACHE_DISKCACHE_Y_VERSIONADO.md).

## Mantenimiento diario (edad y antigüedad)

No calculo edad ni años de servicio al vuelo en SQL al abrir listados; en una PC vieja eso carga la CPU y rompe la idea de leer desde `diskcache`. En su lugar, `tarea_mantenimiento_diario()` (`hospital/tareas/mantenimiento.py`) corre a medianoche. Si la PC estuvo apagada, al arrancar detecta la ventana perdida y lo lanza en un hilo en segundo plano con candado de 30 minutos (`lock_mantenimiento_scheduler`).

Solo actualiza los registros que de verdad cambiaron (`bulk_update` en lotes de 100) e invalida únicamente su caché. En las pruebas que medí:
- Laptop VIT (2.50 GHz), 500 trabajadores: menos de 1 s (termina durante el login).
- Laptop Canaima (1 GHz, 2 GB RAM), 500-800 trabajadores: unos 3 s (termina antes de que lleguen a reportes).

## Middlewares

Este es el orden declarado en `asic_core/settings.py`:

1. `SecurityMiddleware`
2. `WhiteNoiseMiddleware`
3. `CabecerasDeSeguridadMiddleware`
4. `GZipMiddleware` (se omite en modo centralizado porque comprime Caddy)
5. `SessionMiddleware`
6. `CommonMiddleware`
7. `CsrfViewMiddleware`
8. `AuthenticationMiddleware`
9. `MessageMiddleware`
10. `XFrameOptionsMiddleware`
11. `UserAgentMiddleware`
12. `SecurityAuditMiddleware`
13. `MobileTemplateMiddleware`: nunca me convenció el CSS responsive para un sistema así, así que separé plantillas en `pc/` y `mobile/` con su propio JS y CSS (parecido a como hacen algunos bancos).
14. `ServiciosEnLineaMiddleware`
15. `MantenimientoMiddleware`: durante respaldos o restauraciones evita errores bruscos, reconecta solo y mete un minijuego Snake mientras termina.
16. `MonitorRendimientoMiddleware`

Si buscas el mapa de apps y vistas, revisa [MODULOS.md](MODULOS.md).

## Descubrimiento en LAN y app móvil

Para no depender de IP fija en el router, `baliza_udp.py` escucha `ASIC_DISCOVER_PING` en UDP `50505` y responde con la URL HTTPS (`:8443`). La app Android está en `cliente_movil/` (Kotlin/Gradle) y se descarga desde `/app/`. Todo ese flujo lo dejé en [CLIENTE_MOVIL_ASIC.md](CLIENTE_MOVIL_ASIC.md).

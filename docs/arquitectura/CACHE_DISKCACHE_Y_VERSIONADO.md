# Caché en disco (`diskcache`), cifrado y versionado

En PCs con HDD y poca RAM el cuello de botella casi nunca es Python, sino ir a disco contra la BD en cada clic. En `django_app/hospital/cache/` resolví eso con `diskcache` (SQLite WAL en 8 shards) guardado en disco, para que sobreviva a apagones sin tener que recalentar la caché tras cada reinicio.

Elegí `diskcache` por encima de LMDB y Redis por portabilidad: no mete binarios ni servicios aparte, trae TTL/LRU nativo, crece solo hasta `1 GB` sin `map_size` fijo y en pruebas reales responde en `0.4-0.8 ms`.

## Cómo quedó armado

Django llama a `cache.close()` al final de cada petición, así que en `persistente.py` hice `CacheDeConexionAbierta` para anular ese cierre y no reabrir los 8 shards en cada clic.

En `asic_core/settings.py`, la caché apunta a `DataBase/persistent_disk_cache.db/cache_storage_sqlite3` con `SHARDS=8`, `sqlite_journal_mode='WAL'`, `sqlite_synchronous='NORMAL'`, `sqlite_mmap_size=256 MB`, `size_limit=1 GB`, `eviction_policy='least-recently-used'`, `pickle_protocol=5`, `DATABASE_TIMEOUT=30` y `min_compress_len=10 MB` (así no recomprime lo que `cifrada.py` ya pasó por `zlib`).

Para los datos sensibles definí el formato `ASICC2` en `cifrada.py`: deriva una clave de 32 bytes desde `CRYPTO_KEY` con `HKDF-SHA256` (`info=b"asic-cache-v1"`), serializa con `orjson` (sin `pickle.loads()`, lanza `TypeError` si le pasan instancias ORM), comprime con `zlib` y cifra con `AES-GCM` usando el nombre de la clave como AAD. Si alguna entrada viene corrupta, en texto plano, en `ASICC1` o con otra clave, la borro en silencio y la vista la regenera.

Para no depender de `cache.clear()`, en `versiones.py` cada dominio maneja un contador (`CACHE_TRABAJADORES_VERSION_KEY_<estatus>`, `CACHE_NOTICIAS_VERSION_KEY`, `CACHE_IA_VERSION_KEY`, `CACHE_PLANTEL_VERSION_KEY`, `CACHE_NOTIFICACIONES_VERSION_KEY`, `CACHE_PREFERENCIAS_VERSION_KEY`). Al mutar un dato, `incrementar_version_cache()` sube la versión; si quedó alguna escritura atrasada cae en la clave vieja y muere por TTL (`24h`) o LRU.

## Qué se cachea y qué no

Más de 36 módulos usan `diskcache`. Lo principal:
- Listados y buscador de personal (`servicios/personal/listados.py`, `buscador.py`): JSON completo y ligero para los 7 estatus, cifrado con `AES-GCM`, invalidado por estatus y con actualización quirúrgica.
- Catálogos (`asic_catalogos_vacios_v1`, `asic_mapa_catalogos_registro_v1`): sin cifrar, invalidados por `signals/catalogos.py`.
- Sesiones (`cached_db`): respaldo en BD y lectura rápida en caché.
- Reportes y mapa (`servicios/reportes/`): cifrados con `AES-GCM`, invalidados con `CACHE_KEYS_REPORTES_ALL`.
- Noticias, notificaciones, plantel y preferencias: van por sus contadores de versión o señales.
- Planillas dinámicas (`servicios/planillas/cache.py`): cifradas con `AES-GCM`.
- Seguridad y respaldos: bloqueos IP/usuario con TTL exacto, `system_backup_lock` y progreso.

A propósito dejé fuera `auth_user` y `auth_group` (los cambios de permisos o bajas de supervisores tienen que pegar al instante), `/api/trabajadores/detalle/<id>/` (es lectura PK directa y ya la cachea el JS en memoria) y todo lo que sea escritura, exportación o respaldo.

> Si restauras un `.sql` a mano por consola, borra `DataBase/persistent_disk_cache.db/` antes de levantar el servidor. Si restauras desde la web, ASIC la invalida solo.

## `ETag` y `304 Not Modified`

En `hospital/cache/etag.py` até los contadores de versión de `DiskCache` a los headers `ETag` / `If-None-Match`:
- `respuesta_json_etag` revisa el ETag antes de llamar al productor; cuando toca `304` ni descifra AES-GCM ni serializa JSON.
- Envía `private, no-cache` (o `public, no-cache` si no hay PII) junto con `Vary: Cookie, Accept-Encoding`.
- `coincide_etag()` quita el prefijo `W/`/`w/` que mete Caddy al comprimir con `zstd`/`gzip`.

Ya están conectados `/api/trabajadores/completo/<estatus>/`, `/api/trabajadores/detalle/<id>/`, `/api/reporte-scroll/`, `/planillas/obtener_campos/<id>/`, `/api/planillas/catalogos-asic/`, `/api/planillas/trabajador-por-cedula/`, `/api/cargos_por_grado/`, `/api/funciones_por_cargo/`, `/api/arbol-completo/`, `/api/arbol-grado/`, `/api/documento/<pk>/contenido/`, `/noticias/<id>/reaccion/detalles/` y `/app/identidad/`.

En Android (`MainActivity.kt`), el `WebView` usa `WebSettings.LOAD_DEFAULT`, así que respeta `ETag`/`304` e `immutable` sin código extra.

## JSON con `orjson`

Todo el código de producción en `hospital/` pasa por `hospital/nucleo/json_rapido.py` (`de_json`, `a_json_bytes`, `a_json`, `cargar_json_archivo`, `guardar_json_archivo`). Va con `OPT_NON_STR_KEYS`, pasa `Decimal` a `float`, ordena claves con `OPT_SORT_KEYS` cuando hace falta firma determinista y expone `JSONDecodeError = orjson.JSONDecodeError`.

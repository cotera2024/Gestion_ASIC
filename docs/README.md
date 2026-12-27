# Documentación de ASIC

Si quieres entender cómo está armado el sistema:
- [ARQUITECTURA_SISTEMA.md](arquitectura/ARQUITECTURA_SISTEMA.md) — arranque, BD dual, caché y decisiones de diseño
- [MODULOS.md](arquitectura/MODULOS.md) — mapa rápido de `django_app/hospital/`
- [ESQUEMA_BASE_DATOS.md](arquitectura/ESQUEMA_BASE_DATOS.md) — diagramas ER y modelos
- [ARRANQUE_Y_RED_LOCAL.md](arquitectura/ARRANQUE_Y_RED_LOCAL.md) — Caddy, Waitress, perfiles y red
- [CACHE_DISKCACHE_Y_VERSIONADO.md](arquitectura/CACHE_DISKCACHE_Y_VERSIONADO.md) — `DiskCache`, `ETag` y `ASICC2`
- [SEGURIDAD_Y_PORTABILIDAD.md](arquitectura/SEGURIDAD_Y_PORTABILIDAD.md) — controles web, roles, cifrado y portabilidad
- [CLIENTE_MOVIL_ASIC.md](arquitectura/CLIENTE_MOVIL_ASIC.md) — app Android, descubrimiento UDP/TCP y conectores PC

Para operar, restaurar o compilar:
- [GUIA_ADMINISTRACION_CENTRO.md](operaciones/GUIA_ADMINISTRACION_CENTRO.md) — uso diario en el CDI
- [MANUAL_RESTAURACION_SISTEMA.md](arquitectura/MANUAL_RESTAURACION_SISTEMA.md) — restauración web y por consola
- [CONFIGURACION_Y_ENTORNO.md](operaciones/CONFIGURACION_Y_ENTORNO.md) — variables `.env` y archivos en disco
- [GUIA_COMPILACION_Y_DISTRIBUCION.md](operaciones/GUIA_COMPILACION_Y_DISTRIBUCION.md) — firma APK, compilación y `empaquetar.py`

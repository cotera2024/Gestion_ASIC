# Cliente móvil Android y conectores de escritorio

Al principio intenté fijar la IP del servidor en un ASIC real, pero en varios routers fallaba y terminaba obligando a la gente a pasarse la IP nueva cada vez que cambiaba. Para quitarles ese dolor de cabeza armé la app Android (`cliente_movil/`), los conectores en C (`lanzadores/`) y la baliza UDP (`core_config/scripts/baliza_udp.py`).

## Lo que me encontré en las redes de los CDI

- Hay routers que bloquean el broadcast UDP pero dejan pasar TCP sin problema: el QR abría bien en el navegador (`https://<IP>:8443/`), pero la app no recibía ni un paquete en el puerto `50505`.
- Cuando el Wi-Fi no tiene internet y el teléfono deja el 4G encendido, Android (sobre todo Xiaomi, Tecno, Infinix y Huawei) desvía en silencio los sockets por datos móviles, donde la IP privada obviamente no existe.
- En algunos centros el servidor cae en `192.168.0.x` y el teléfono en `192.168.1.x` por subredes `/23`, `/22` o VLANs separadas.
- En navegadores móviles, el certificado local de Caddy (`tls internal`) mete alertas y bloquea el micrófono. Con la app nativa valido contra mi propio almacén local de certificados raíz por centro.

## Descubrimiento en 3 capas

Tanto la app como los conectores de PC prueban en cascada hasta dar con el servidor:

| Capa | Mecanismo | Parámetros principales |
| :--- | :--- | :--- |
| 1 | Radiobaliza UDP `50505` | Android: `2200 ms`, ráfagas cada `650 ms`, espera `350 ms` para 2do servidor. PC: 3 intentos de `900 ms`. |
| 2a | TCP `:8443` a IPs conocidas | Android: `850 ms` TCP + `/app/identidad/`. PC: `1000 ms` sobre `ultimo_servidor.txt`. |
| 2b | Barrido paralelo TCP `:8443` | Android: 64 hilos, `500 ms`/host, soporta `/24` y bloque vecino en `/23`..`/16`. PC: lotes de 60 sockets con `select()`, `.2..254` antes de `.1`. |
| 3 | IP o URL manual (`Conectar por IP`) | Solo Android. Para VLANs donde el Wi-Fi no comparte subred. |

## La app Android (`cliente_movil/`)

Está armada con AGP `8.2.2`, Kotlin `1.9.22`, `compileSdk`/`targetSdk 34`, `minSdk 24` (Android 7+) y Java/Kotlin 17. El código vive en `cliente_movil/app/src/main/java/ve/gob/asic/movil/`:

`RedLocalWifi.kt` amarra el proceso y los sockets a `TRANSPORT_WIFI` vía `NetworkCallback` sin exigir `NET_CAPABILITY_INTERNET`, así Android no se escapa por 4G. También calcula el broadcast dirigido y cae a `NetworkInterface` en Hotspot o Ethernet USB.

`DiscoveryService.kt` ejecuta las 3 capas. Solo acepta `https://` con IP privada RFC 1918 y confirma `/app/identidad/` (`"sistema": "ASIC"`) para no terminar abriendo un router o una impresora que también escuche en `8443`.

`ConfianzaServidor.kt` guarda en `SharedPreferences` los centros autorizados (huella SHA-256, `root.crt`, `DatosPlantel`, `ultimoHost`). Si el usuario pasa a un segundo CDI le pide confirmar una vez y limpia cookies al cambiar para no mezclar sesiones.

`DescargaSegura.kt` reemplaza al `DownloadManager` de Android (que rechazaba certificados locales) y baja los archivos a `Descargas/ASIC` vía `MediaStore` o almacenamiento público en Android 7-9.

`MainActivity.kt` monta el `WebView` + `WebChromeClient` (micrófono, cámara/galería con `FileProvider`, geolocalización solo del origen verificado), el puente JS `window.ASICNativo` (`imprimir`, `vibrar`, `habilitarRecarga`, `mantenerPantalla`), reconexión automática ante `502/503/504` y doble toque Atrás para salir.

## Conectores de escritorio (`lanzadores/`)

Los dejé como binarios nativos en C sin dependencias externas:
- `lanzadores/conectar_asic.c` genera `Conectar_ASIC.exe` (64-bit) y `Conectar_ASIC_32.exe` (32-bit), con caché en `%APPDATA%\SistemaASIC\ultimo_servidor.txt`.
- `lanzadores/conectar_asic_linux.c` genera `Conectar_ASIC`, `Conectar_ASIC_32` (Canaima), `conectar-asic.deb` y `conectar-asic-i386.deb`, con caché en `~/.config/sistema-asic/ultimo_servidor.txt`.

Siguen la misma lógica de 3 pasos (UDP `50505` por broadcast dirigido de cada interfaz, TCP directo a caché y barrido en lotes de 60 sockets para caber en `FD_SETSIZE = 64` de Winsock). La función `es_url_segura()` filtra esquemas, metacaracteres y hosts fuera de RFC 1918 o `.local`.

## Qué hay del lado del servidor

`django_app/core_config/scripts/baliza_udp.py` escucha en `0.0.0.0:50505`, lee `core_config/data/plantel_identidad.json` y responde `ASIC_DISCOVER_PONG|https://<IP>:8443|<NOMBRE_PLANTEL>|<JSON_PLANTEL>`.

En `hospital/views/publico/portada.py` quedaron tres endpoints: `/app/` (portal y QR), `/app/descargar/` (APK) y `/app/identidad/` (JSON con metadatos del centro y versión del APK). El certificado (`root.crt`) lo sirve Caddy en `/asic-certificado.crt`.

### Vistas en teléfono (`ASIC Móvil`)

<table>
  <tr>
    <td align="center"><img src="../capturas_mobile/publico/descarga_app.webp" alt="Descarga app móvil" width="180"><br><sub>Portal /app/</sub></td>
    <td align="center"><img src="../capturas_mobile/panel/panel_principal.webp" alt="Panel móvil" width="180"><br><sub>Panel principal</sub></td>
    <td align="center"><img src="../capturas_mobile/constancias/submenu.webp" alt="Constancias móvil" width="180"><br><sub>Constancias</sub></td>
    <td align="center"><img src="../capturas_mobile/biblioteca/biblioteca.webp" alt="Biblioteca móvil" width="180"><br><sub>Biblioteca</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="../capturas_mobile/noticias/portal_noticias.webp" alt="Noticias móvil" width="180"><br><sub>Noticias</sub></td>
    <td align="center"><img src="../capturas_mobile/reportes/dashboard_reportes.webp" alt="Reportes móvil" width="180"><br><sub>Reportes</sub></td>
    <td align="center"><img src="../capturas_mobile/asistente/asistente_ia.webp" alt="Asistente IA móvil" width="180"><br><sub>Asistente IA</sub></td>
    <td align="center"><img src="../capturas_mobile/publico/constancia_trabajo.webp" alt="Constancia pública móvil" width="180"><br><sub>Constancia pública</sub></td>
  </tr>
</table>

## Actualización del APK en LAN

En el servidor, `django_app/static/descargas/apk_version.json` marca la versión publicada:

```json
{
  "version_code": 1,
  "version_name": "1.0.0",
  "notas": "Versión base oficial de ASIC Móvil."
}
```

`/app/identidad/` devuelve esos campos y mete el `mtime` en el `ETag`. Al terminar de cargar (`onPageFinished`), `MainActivity.kt` compara `apk_version_code` con el instalado; si hay uno más nuevo y el usuario no lo omitió, ofrece bajarlo con `DescargaSegura` a `Descargas/ASIC/SistemaASIC.apk`.

Si vas a firmar, compilar o empaquetar una versión nueva, los comandos de `keytool`, `keystore.properties` y `empaquetar.py` están en [GUIA_COMPILACION_Y_DISTRIBUCION.md](../operaciones/GUIA_COMPILACION_Y_DISTRIBUCION.md).

## Problemas que ya me topé

- El QR abría en Chrome pero la app no encontraba el servidor: el router estaba filtrando UDP `50505`. Para eso metí la Capa 2 (barrido TCP `:8443` + `/app/identidad/`).
- El conector de PC no encuentra en Wi-Fi restrictivo: hay que abrir TCP `8443` y UDP `50505` en el firewall del servidor.
- No conecta si hay 4G encendido: lo resuelve `RedLocalWifi.kt` forzando `TRANSPORT_WIFI`.
- Sale `502/503/504` al abrir: Caddy arrancó antes que Django/MariaDB; la app muestra espera y reintenta sola.
- Dos servidores ASIC en la misma Wi-Fi: la ventana de `350 ms` recoge ambos y `MainActivity` saca selector.

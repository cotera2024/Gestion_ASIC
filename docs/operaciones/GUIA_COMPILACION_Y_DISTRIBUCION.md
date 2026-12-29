# Compilación, firma y empaquetado

## Carpetas de trabajo

| Carpeta | Contenido | Nota |
| :--- | :--- | :--- |
| `ASIC/` | Repo Git principal (`django_app/`, `cliente_movil/`, `lanzadores/`, `docs/`, `empaquetar.py`) | `empaquetar.py` siempre saca de `git archive HEAD` |
| `ASIC-Linux/` | Carpeta portable Linux 64-bit | No borrar `runtime/` (Python 3.12 + Caddy) |
| `ASIC-Windows/` | Carpeta portable Windows 64-bit | No borrar `runtime/` (Python 3.12 + Caddy + DLLs C++) |
| `ASIC-Paquetes/` | MariaDB portable (Linux y Windows) + `qt-linux/` | Base reutilizable enlazada por `empaquetar.py` |
| `distribucion/` | `ASIC-Linux-1.0.zip`, `ASIC-Windows-1.0.zip`, `SHA256SUMS.txt` | Salida final |
| `utilidades/` | Credenciales externas y material privado de apoyo | Fuera de Git y de los ZIP |

## Preparar el entorno de empaquetado desde cero

Si vas a generar los ZIP portables en una máquina nueva donde solo clonaste el repositorio (`ASIC/`), crea primero las carpetas hermanas al mismo nivel que `ASIC/`:

```bash
mkdir -p ASIC-Paquetes/qt-linux ASIC-Linux/runtime/python ASIC-Linux/runtime/caddy \
         ASIC-Windows/runtime/python ASIC-Windows/runtime/caddy distribucion
```

Luego coloca los binarios base en cada carpeta (no van en Git):

1. **MariaDB portable en `ASIC-Paquetes/`:**
   - Linux: descarga `mariadb-12.3.3-linux-systemd-x86_64.tar.gz` desde mariadb.org y déjalo comprimido en `ASIC-Paquetes/`.
   - Windows: descarga `mariadb-10.11.16-winx64.zip` desde mariadb.org y déjalo comprimido en `ASIC-Paquetes/`.
2. **Librerías Qt para Linux en `ASIC-Paquetes/qt-linux/`:**
   - Copia las librerías del sistema que necesita PyQt5 en equipos sin entorno Qt completo (al menos `libxkbcommon.so*` y `libxkbcommon-x11.so*`, compatibles con GLIBC 2.31 o menor). `empaquetar.py` las copia dentro de `PyQt5/Qt5/lib/`.
3. **Python 3.12 portable en `runtime/python/`:**
   - Linux: extrae una build portable de Python 3.12 (por ejemplo `python-build-standalone` para `x86_64-unknown-linux-gnu`) en `ASIC-Linux/runtime/python/` de modo que exista `ASIC-Linux/runtime/python/bin/python3`. Este binario también se usa para instalar las dependencias de Windows.
   - Windows: extrae el paquete embebible/portable de Python 3.12 (`amd64`) en `ASIC-Windows/runtime/python/` de modo que existan `python.exe` y `pythonw.exe`.
4. **Caddy portable en `runtime/caddy/`:**
   - Linux: coloca el binario `caddy` (Linux `amd64`) en `ASIC-Linux/runtime/caddy/caddy` y dale permiso de ejecución (`chmod +x`).
   - Windows: coloca `caddy.exe` (Windows `amd64`) en `ASIC-Windows/runtime/caddy/caddy.exe`.

Si solo quieres correr el sistema en local con MariaDB y Caddy (sin empaquetar ZIPs), no necesitas esas carpetas hermanas: basta con colocar el archivo de MariaDB en `ASIC/DataBase/` y Caddy en `ASIC/runtime/caddy/`, y arrancar con `HOSPITAL_OFFLINE.sh` o `HOSPITAL_OFFLINE.bat`.

## Orden para sacar un release

1. Editar y probar en `ASIC/`.
2. Si tocó `cliente_movil/`: recompilar APK y actualizar `django_app/static/descargas/SistemaASIC.apk` + `apk_version.json`.
3. Si tocó `lanzadores/`: recompilar binarios y `.deb`.
4. Correr `manage.py check` y `collectstatic` (si cambiaron estáticos).
5. `git commit` en `ASIC/` (sin commit, `empaquetar.py` ignora el cambio).
6. Correr `empaquetar.py` y chequear `distribucion/SHA256SUMS.txt`.

## APK Android (`cliente_movil/`)

Necesitas OpenJDK 17 o 21 y Android SDK (`$ANDROID_HOME`) con `platforms;android-34`, `build-tools;34.0.0` y `platform-tools` (o `sdk.dir` en `ASIC/cliente_movil/local.properties`).

`*.jks`, `*.keystore` y `keystore.properties` están en `.gitignore` y nunca van al repo (`.github/workflows/ci_backend.yml` falla si ve alguno rastreado). Sin `ASIC/cliente_movil/keystore.properties`, `build.gradle.kts` firma en `debug`.

Crear keystore propio:

```bash
keytool -genkeypair -v -keystore ASIC/cliente_movil/mi-release.jks -alias asic \
  -keyalg RSA -keysize 2048 -validity 10000
```

`ASIC/cliente_movil/keystore.properties`:

```properties
storeFile=../mi-release.jks
storePassword=<clave_almacen>
keyAlias=asic
keyPassword=<clave_llave>
```

Si un teléfono ya tiene el APK firmado con otra llave, Android no actualiza encima: hay que desinstalar e instalar la nueva (los datos siguen en el servidor Django).

Compilar release (`--offline -x lintVital*` si no hay internet):

```bash
cd ASIC/cliente_movil
ANDROID_HOME="$ANDROID_HOME" ./gradlew clean assembleRelease \
  -x lintVitalRelease -x lintVitalAnalyzeRelease -x lintVitalReportRelease --offline
```

Publicar nueva versión:
1. Subir `versionCode` y `versionName` en `ASIC/cliente_movil/app/build.gradle.kts`.
2. Copiar `app/build/outputs/apk/release/app-release.apk` a `ASIC/django_app/static/descargas/SistemaASIC.apk`.
3. Actualizar `version_code`, `version_name` y `notas` en `ASIC/django_app/static/descargas/apk_version.json`.
4. Verificar firma y hash:

> Política de binarios en Git: los lanzadores y conectores (`lanzadores/` y `static/descargas/`) pesan menos de 1 MB en conjunto y se conservan en el repositorio para que `empaquetar.py` y el portal QR funcionen offline sin depender de descargas previas desde Releases. En cambio, `SistemaASIC.apk` (~4.8 MB) solo debe commitearse al cerrar una versión real (`v1.0`, `v1.1`, `v1.2`), evitando subir APKs en cada corrección menor para no engordar el historial de Git.

```bash
"$ANDROID_HOME/build-tools/34.0.0/apksigner" verify --print-certs ASIC/django_app/static/descargas/SistemaASIC.apk
sha256sum ASIC/cliente_movil/app/build/outputs/apk/release/app-release.apk ASIC/django_app/static/descargas/SistemaASIC.apk
```

## Conectores y lanzadores (`lanzadores/`)

Requiere Python con `ziglang` y `pillow` (sin clave privada). La primera pasada con Zig tarda 3-4 min armando cachés (`musl`/`mingw`); después tarda segundos.

```bash
cd ASIC/lanzadores
python3 -u compilar_exe.py
```

Salida:
- Lanzadores: `Sistema ASIC.exe` y `Sistema ASIC`
- Conectores Windows en `django_app/static/descargas/`: `Conectar_ASIC.exe` (64-bit), `Conectar_ASIC_32.exe` (32-bit)
- Conectores Linux en `django_app/static/descargas/`: `Conectar_ASIC`, `Conectar_ASIC_32`, `conectar-asic.deb`, `conectar-asic-i386.deb`
- Copia `SistemaASIC.apk` si ya existe el build release

## Chequeo y commit

```bash
cd ASIC/django_app
modo_db=sqlite ../../ASIC-Linux/runtime/python/bin/python3 manage.py check
modo_db=sqlite ../../ASIC-Linux/runtime/python/bin/python3 manage.py collectstatic --noinput --clear

cd ..
git status -s && git add -A && git commit -m "Mensaje del cambio"
```

## Empaquetar

`empaquetar.py` limpia `ASIC-Linux/` y `ASIC-Windows/` respetando `runtime/`, extrae `git archive HEAD` dejando fuera archivos de desarrollo (`tests/`, `cliente_movil/`, `lanzadores/`, `empaquetar.py`, `requirements*.txt`, `media/imagenes_noticias/`), enlaza MariaDB desde `ASIC-Paquetes/`, reinstala librerías, valida GLIBC en Linux y subsistema GUI en Windows, y arma los ZIP + `distribucion/SHA256SUMS.txt`.

En Linux, `empaquetar.py` poda automáticamente el tarball de MariaDB reutilizando `podar_mariadb_portable()` (`setup_first_run.py`) y guarda una copia en caché en `ASIC-Paquetes/.podado/`. Solo se quitan pruebas (`mariadb-test`, `mysql-test`, `sql-bench`), cabeceras `include/`, manuales, librerías estáticas `.a` y motores opcionales que el sistema no usa (RocksDB, Mroonga, Spider, DuckDB, etc.); no se toca nada de lo que necesita InnoDB, `mariadbd`, `mariadb-dump` ni `mariadb-install-db`, así que la base de datos funciona igual con un paquete mucho más liviano.

```bash
cd ASIC
python3 -u empaquetar.py todos --version 1.0          # completo (requiere internet)
python3 -u empaquetar.py linux --version 1.0          # solo Linux
python3 -u empaquetar.py windows --version 1.0        # solo Windows
python3 -u empaquetar.py todos --sin-librerias        # rápido si no cambió requirements*.txt
python3 -u empaquetar.py todos --sin-zip              # solo carpetas para prueba local
```

Validar al final:

```bash
cd distribucion && sha256sum -c SHA256SUMS.txt
```

Revisar que `ASIC-Linux/DataBase/` solo tenga `mariadb-12.3.3-linux-systemd-x86_64.tar.gz`, `ASIC-Windows/DataBase/` solo `mariadb-10.11.16-winx64.zip`, y que no se haya colado ningún `.env`, `system_config.json`, `drive_auth/` ni `.sqlite3`.

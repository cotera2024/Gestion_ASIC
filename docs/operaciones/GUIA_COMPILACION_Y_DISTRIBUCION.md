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

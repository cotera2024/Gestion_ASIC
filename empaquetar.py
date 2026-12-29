#!/usr/bin/env python3
import argparse
import hashlib
import io
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent
RAIZ = REPO.parent
PAQUETES = RAIZ / "ASIC-Paquetes"
SALIDA = RAIZ / "distribucion"

GLIBC_MAXIMA = (2, 31)
PLATAFORMAS_LINUX = [
    "manylinux_2_28_x86_64", "manylinux_2_27_x86_64", "manylinux_2_24_x86_64", "manylinux_2_17_x86_64",
    "manylinux2014_x86_64", "manylinux_2_12_x86_64", "manylinux2010_x86_64", "manylinux_2_5_x86_64", "manylinux1_x86_64",
]

LARGO_MAXIMO_RUTA = 200

SIN_COMPRIMIR = {".gz", ".zip", ".whl", ".png", ".jpg", ".jpeg", ".webp", ".avif", ".woff", ".woff2", ".mp3", ".ogg"}

FUERA_DEL_PAQUETE = [
    r"\.gitignore", r"\.gitattributes", r"empaquetar\.py", r"requirements.*\.txt",
    r"django_app/hospital/tests(/.*|\.py)",
    r"django_app/media/imagenes_noticias/.*", r"lanzadores/.*",
    r"cliente_movil/.*",
]

COMUNES = [
    r".*/__pycache__/.*\.opt-\d\.pyc",
    r".*\.pyi",
    r".*/(numpy|pandas)/(.*/)?tests/.*",
    r".*/PyQt5/(Qt5/qml|Qt5/translations|bindings|uic)/.*",
]
SOBRANTES = {
    "linux": COMUNES + [
        r"runtime/python/(include|share)/.*",
        r"runtime/python/bin/(?!python3$).*",
        r"runtime/python/lib/(itcl|tcl|tk|thread|pkgconfig|libtcl).*",
        r"runtime/python/lib/libpython3\.12\.so",
        r"runtime/python/lib/python3\.12/(test|idlelib|tkinter|turtledemo|ensurepip|lib2to3|config-.*)/.*",
        r"runtime/python/lib/python3\.12/lib-dynload/_tkinter.*",
        r"runtime/python/lib/python3\.12/site-packages/(pip|setuptools|wheel)(-[^/]*)?/.*",
    ],
    "windows": COMUNES + [
        r"runtime/python/(include|libs|Scripts|tcl)/.*",
        r"runtime/python/DLLs/(_tkinter|tcl|tk|t9).*",
        r"runtime/python/Lib/(test|idlelib|tkinter|turtledemo|ensurepip|lib2to3)/.*",
        r"runtime/python/Lib/site-packages/(pip|setuptools|wheel)(-[^/]*)?/.*",
    ],
}

PROHIBIDOS = re.compile(
    r"(^|/)(\.env|.*\.sqlite3(-.*)?|system_config\.json|system_analysis\.env|panel\.json|client_secrets?.*\.json"
    r"|credentials\.json|drive_auth/.*|.*\.(pem|key|log|pid)|apikeys.*|persistent_disk_cache\.db/.*|mariadb_portable/.*)$"
)

COPIAS = {
    "linux": {"carpeta": "ASIC-Linux", "lanzador": "HOSPITAL_OFFLINE.sh", "mariadb": "mariadb-12.3.3-linux-systemd-x86_64.tar.gz"},
    "windows": {"carpeta": "ASIC-Windows", "lanzador": "HOSPITAL_OFFLINE.bat", "mariadb": "mariadb-10.11.16-winx64.zip"},
}
LANZADORES = {c["lanzador"] for c in COPIAS.values()}

LIBRERIAS_QT_LINUX = PAQUETES / "qt-linux"


def fallar(mensaje):
    sys.exit(f"ERROR: {mensaje}")


def ejecutar(*comando, **opciones):
    subprocess.run([str(c) for c in comando], check=True, **opciones)


def verificar_requisitos(copias):
    for clave in copias:
        copia = RAIZ / COPIAS[clave]["carpeta"]
        if not (copia / "runtime" / "python").is_dir() or not (copia / "runtime" / "caddy").is_dir():
            fallar(f"Falta {copia}/runtime con Python y Caddy.")
        if not (PAQUETES / COPIAS[clave]["mariadb"]).is_file():
            fallar(f"Falta {PAQUETES / COPIAS[clave]['mariadb']}.")
    if "linux" in copias and not any(LIBRERIAS_QT_LINUX.glob("libxkbcommon*")):
        fallar(f"Faltan las librerías de Qt en {LIBRERIAS_QT_LINUX}.")
    if not (RAIZ / "ASIC-Linux" / "runtime" / "python" / "bin" / "python3").exists():
        fallar("El Python de ASIC-Linux hace falta también para preparar la copia de Windows.")
    if subprocess.run(["git", "status", "--porcelain"], cwd=REPO, capture_output=True, text=True).stdout.strip():
        print("AVISO: hay cambios sin commit y no irán en el paquete.")


def regenerar_contenido(clave):
    copia = RAIZ / COPIAS[clave]["carpeta"]
    print(f"[{clave}] Copiando el sistema desde el último commit...")
    for nombre in os.listdir(copia):
        if nombre == "runtime":
            continue
        ruta = copia / nombre
        shutil.rmtree(ruta) if ruta.is_dir() else ruta.unlink()

    otro_lanzador = LANZADORES - {COPIAS[clave]["lanzador"]}
    archivo = subprocess.run(["git", "archive", "--format=tar", "HEAD"], cwd=REPO, capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archivo)) as tar:
        for miembro in tar.getmembers():
            if miembro.name in otro_lanzador or any(re.fullmatch(p, miembro.name) for p in FUERA_DEL_PAQUETE):
                continue
            if clave == "windows" and (
                "conectar-asic" in miembro.name
                or miembro.name.endswith("/Conectar_ASIC")
                or miembro.name.endswith("/Conectar_ASIC_32")
            ):
                continue
            tar.extract(miembro, copia, filter="data")

    colocar_acceso(clave, copia)
    (copia / "DataBase").mkdir(exist_ok=True)
    archivo_mariadb = PAQUETES / COPIAS[clave]["mariadb"]
    if clave == "linux":
        archivo_mariadb = preparar_mariadb_linux_podado(archivo_mariadb)
    os.link(archivo_mariadb, copia / "DataBase" / COPIAS[clave]["mariadb"])


def preparar_mariadb_linux_podado(origen: Path) -> Path:
    # El tarball oficial de MariaDB para Linux inflaba el paquete en cientos de MB con
    # extras que ASIC nunca usa (suites mariadb-test/mysql-test, cabeceras include/,
    # librerías estáticas .a y motores opcionales como RocksDB, Mroonga o Spider).
    # Quitar esos sobrantes con podar_mariadb_portable() aligera el ZIP sin romper la BD:
    # se conservan intactos mariadbd, mariadb-dump, mariadb-install-db, las .so e InnoDB.
    cache_dir = PAQUETES / ".podado"
    cache_dir.mkdir(exist_ok=True)
    stat_origen = origen.stat()
    marca = f"{stat_origen.st_size}_{int(stat_origen.st_mtime)}"
    destino = cache_dir / f"{origen.stem}_{marca}.tar.gz"
    if destino.is_file():
        return destino

    scripts_dir = str(REPO / "django_app" / "core_config" / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from setup_first_run import podar_mariadb_portable

    print(f"[linux] Podando tarball de MariaDB ({origen.name}) para aligerar el paquete...")
    temporal = destino.with_suffix(".tmp")
    # Se limpia el .tmp ante cualquier error o Ctrl+C para no dejar tarballs a medio escribir en caché.
    try:
        with tempfile.TemporaryDirectory(prefix="asic_mariadb_poda_") as tmp:
            raiz_tmp = Path(tmp)
            with tarfile.open(origen, "r:gz") as tar_in:
                tar_in.extractall(raiz_tmp, filter="tar")
            carpetas = [p for p in raiz_tmp.iterdir() if p.is_dir()]
            if len(carpetas) != 1:
                fallar(f"Estructura inesperada dentro de {origen.name}.")
            carpeta_bd = carpetas[0]
            podar_mariadb_portable(carpeta_bd)
            with tarfile.open(temporal, "w:gz", compresslevel=6) as tar_out:
                tar_out.add(carpeta_bd, arcname=carpeta_bd.name)

        temporal.replace(destino)
    except BaseException:
        temporal.unlink(missing_ok=True)
        raise
    antes_mb = stat_origen.st_size / (1024 * 1024)
    despues_mb = destino.stat().st_size / (1024 * 1024)
    print(f"[linux] MariaDB podado: {antes_mb:.1f} MB -> {despues_mb:.1f} MB")
    return destino


def colocar_acceso(clave, copia):
    if clave == "windows":
        shutil.copy2(REPO / "lanzadores" / "Sistema ASIC.exe", copia / "Sistema ASIC.exe")
        return
    shutil.copy2(REPO / "lanzadores" / "Sistema ASIC", copia / "Sistema ASIC")
    (copia / "Sistema ASIC").chmod(0o755)


def instalar_librerias(clave):
    print(f"[{clave}] Instalando librerías...")
    python_linux = RAIZ / "ASIC-Linux" / "runtime" / "python" / "bin" / "python3"
    requisitos, drive = REPO / "requirements.txt", REPO / "requirements-drive.txt"
    ruedas = SALIDA / ".ruedas"
    ejecutar(python_linux, "-m", "pip", "wheel", "--quiet", "--no-deps", "-w", ruedas, "docopt")
    cruzado = [python_linux, "-m", "pip", "install", "--quiet", "--upgrade", "--find-links", ruedas, "--python-version", "3.12", "--implementation", "cp", "--only-binary=:all:"]
    sitio = RAIZ / "ASIC-Linux" / "runtime" / "python" / "lib" / "python3.12" / "site-packages"
    if clave == "windows":
        sitio = RAIZ / "ASIC-Windows" / "runtime" / "python" / "Lib" / "site-packages"
    for elemento in sitio.iterdir():
        if elemento.is_dir() and not elemento.name.startswith("pip"):
            shutil.rmtree(elemento)
    if clave == "linux":
        cruzado += ["--target", sitio] + [opcion for p in PLATAFORMAS_LINUX for opcion in ("--platform", p)]
        ejecutar(*cruzado, "-r", requisitos)
        ejecutar(*cruzado, "--no-deps", "-r", drive)
        copiar_librerias_qt(sitio)
    else:
        cruzado += ["--target", sitio, "--platform", "win_amd64"]
        ejecutar(*cruzado, "-r", requisitos)
        ejecutar(*cruzado, "--no-deps", "-r", drive)
        ejecutar(*cruzado, "tzdata", "colorama")
        copiar_dlls_windows()
    shutil.rmtree(ruedas)
    print(f"[{clave}] Precompilando librerías...")
    ejecutar(python_linux, "-m", "compileall", "-q", "--invalidation-mode", "unchecked-hash", "-x", r"/(pip|setuptools|wheel)/", sitio)


def copiar_dlls_windows():
    destino = RAIZ / "ASIC-Windows" / "runtime" / "python"
    dlls_requeridas = {"msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "concrt140.dll", "vcruntime140.dll", "vcruntime140_1.dll"}
    with zipfile.ZipFile(PAQUETES / COPIAS["windows"]["mariadb"]) as z:
        for miembro in z.namelist():
            nombre = Path(miembro).name.lower()
            if "/bin/" in miembro and nombre in dlls_requeridas:
                objetivo = destino / Path(miembro).name
                if not objetivo.exists():
                    with z.open(miembro) as src, open(objetivo, "wb") as dst:
                        shutil.copyfileobj(src, dst)


def copiar_librerias_qt(sitio):
    for libreria in LIBRERIAS_QT_LINUX.iterdir():
        shutil.copy2(libreria, sitio / "PyQt5" / "Qt5" / "lib" / libreria.name)


def archivos_del_paquete(clave):
    copia = RAIZ / COPIAS[clave]["carpeta"]
    sobrantes = [re.compile(p) for p in SOBRANTES[clave]]
    for carpeta, _, nombres in os.walk(copia, followlinks=True):
        for nombre in nombres:
            ruta = Path(carpeta) / nombre
            relativa = ruta.relative_to(copia).as_posix()
            if any(p.fullmatch(relativa) for p in sobrantes) or not ruta.exists():
                continue
            yield ruta, relativa


def glibc_requerida(ruta):
    salida = subprocess.run(["objdump", "-T", str(ruta)], capture_output=True, text=True, errors="replace").stdout
    return max((tuple(int(n) for n in v.split(".")) for v in re.findall(r"GLIBC_(\d+\.\d+(?:\.\d+)?)", salida)), default=(0,))


def verificar_glibc(archivos):
    binarios = [r for r in archivos if re.search(r"\.so(\.|$)", r[1]) or r[1].endswith("bin/python3")]
    excedidos = [relativa for ruta, relativa in binarios if glibc_requerida(ruta)[:2] > GLIBC_MAXIMA]
    if excedidos:
        fallar(f"Estas librerías no corren en Linux Mint 20: {excedidos[:10]}")


def subsistema_pe(ruta):
    datos = Path(ruta).read_bytes()
    inicio = int.from_bytes(datos[0x3C:0x40], "little")
    return int.from_bytes(datos[inicio + 24 + 68:inicio + 24 + 70], "little")


def verificar_paquete(clave, archivos):
    fuera_de_librerias = [r for _, r in archivos if not r.startswith("runtime/")]
    prohibidos = [r for r in fuera_de_librerias if PROHIBIDOS.search(r)]
    if prohibidos:
        fallar(f"El paquete de {clave} contiene archivos privados: {prohibidos[:10]}")
    relativas = {r for _, r in archivos}
    obligatorios = {
        "linux": ["Sistema ASIC", "django_app/core_config/scripts/abrir_asic.py", "HOSPITAL_OFFLINE.sh", "runtime/python/bin/python3", "runtime/caddy/caddy", "django_app/manage.py", "django_app/core_config/scripts/panel.py", "django_app/static/descargas/SistemaASIC.apk"],
        "windows": ["Sistema ASIC.exe", "django_app/core_config/scripts/abrir_asic.py", "HOSPITAL_OFFLINE.bat", "runtime/python/python.exe", "runtime/python/pythonw.exe", "runtime/caddy/caddy.exe", "django_app/manage.py", "django_app/core_config/scripts/panel.py", "django_app/static/descargas/SistemaASIC.apk"],
    }[clave] + [f"DataBase/{COPIAS[clave]['mariadb']}"]
    faltan = [r for r in obligatorios if r not in relativas]
    if faltan:
        fallar(f"Al paquete de {clave} le falta: {faltan}")
    if clave == "linux":
        verificar_glibc(archivos)
    if clave == "windows":
        if subsistema_pe(RAIZ / COPIAS[clave]["carpeta"] / "Sistema ASIC.exe") != 2:
            fallar("Sistema ASIC.exe se compiló como programa de consola.")
        for dll in ("runtime/python/vcruntime140.dll", "runtime/python/vcruntime140_1.dll", "runtime/python/msvcp140.dll"):
            if dll not in relativas:
                fallar(f"Al paquete de Windows le falta la librería del sistema {dll}")
        sitio = "runtime/python/Lib/site-packages/"
        for modulo in ("tzdata/__init__.py", "pymysql/__init__.py", "PyQt5/QtWidgets.pyd", "PyQt5/QtNetwork.pyd", "waitress/__init__.py", "cryptography/__init__.py", "argon2/__init__.py"):
            if sitio + modulo not in relativas:
                fallar(f"Al paquete de Windows le falta la librería {modulo}")
        if any(r.endswith(".so") or ".so." in r for r in relativas if r.startswith(sitio)):
            fallar("El paquete de Windows contiene librerías de Linux.")
    largo = max(len(r) for r in relativas) + len(COPIAS[clave]["carpeta"]) + 1
    if clave == "windows" and largo > LARGO_MAXIMO_RUTA:
        fallar(f"Hay rutas de {largo} caracteres: fallarían al descomprimir en Windows.")
    print(f"[{clave}] {len(relativas)} archivos verificados. Ruta más larga: {largo} caracteres.")


def crear_zip(clave, version, archivos=None):
    if archivos is None:
        archivos = sorted(archivos_del_paquete(clave), key=lambda a: a[1])
        verificar_paquete(clave, archivos)
    carpeta = COPIAS[clave]["carpeta"]
    destino = SALIDA / f"{carpeta}-{version}.zip"
    temporal = destino.with_suffix(".zip.tmp")
    print(f"[{clave}] Comprimiendo...")
    with zipfile.ZipFile(temporal, "w", compresslevel=6) as paquete:
        for ruta, relativa in archivos:
            info = zipfile.ZipInfo.from_file(ruta, f"{carpeta}/{relativa}", strict_timestamps=False)
            info.compress_type = zipfile.ZIP_STORED if ruta.suffix.lower() in SIN_COMPRIMIR else zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | (0o755 if os.access(ruta, os.X_OK) else 0o644)) << 16
            with open(ruta, "rb") as origen, paquete.open(info, "w", force_zip64=True) as salida:
                shutil.copyfileobj(origen, salida, 1024 * 1024)
    temporal.replace(destino)
    return destino


def huella(ruta):
    calculo = hashlib.sha256()
    with open(ruta, "rb") as archivo:
        for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
            calculo.update(bloque)
    return calculo.hexdigest()


def minificar_activos_web(clave):
    copia = RAIZ / COPIAS[clave]["carpeta"]
    base = copia / "django_app" / "static" / "static_templates"
    terser = shutil.which("terser")
    cleancss = shutil.which("cleancss")
    js_ok = css_ok = 0
    if terser and (base / "js").is_dir():
        for archivo in sorted((base / "js").rglob("*.js")):
            if archivo.name.endswith(".min.js"):
                continue
            res = subprocess.run([terser, str(archivo), "--compress", "--mangle", "--output", str(archivo)], capture_output=True, text=True)
            if res.returncode == 0:
                js_ok += 1
    if cleancss and (base / "css").is_dir():
        for archivo in sorted((base / "css").rglob("*.css")):
            if archivo.name.endswith(".min.css"):
                continue
            res = subprocess.run([cleancss, "-o", str(archivo), str(archivo)], capture_output=True, text=True)
            if res.returncode == 0:
                css_ok += 1
    if js_ok or css_ok:
        print(f"[{clave}] Activos minificados: {js_ok} JS (compress+mangle), {css_ok} CSS.")


def main():
    argumentos = argparse.ArgumentParser(description="Genera los ZIP de distribución del Sistema ASIC.")
    argumentos.add_argument("sistema", nargs="?", choices=["linux", "windows", "todos"], default="todos")
    argumentos.add_argument("--version", default="1.0")
    argumentos.add_argument("--sin-zip", action="store_true", help="Solo regenera y prepara las carpetas de trabajo sin crear los ZIPs")
    argumentos.add_argument("--sin-librerias", action="store_true", help="No reinstala dependencias de pip (usa las existentes en runtime)")
    opciones = argumentos.parse_args()

    copias = ["linux", "windows"] if opciones.sistema == "todos" else [opciones.sistema]
    verificar_requisitos(copias)
    SALIDA.mkdir(exist_ok=True)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    accion = "Preparando áreas de trabajo de" if opciones.sin_zip else "Empaquetando"
    print(f"{accion} la versión {opciones.version} desde el commit {commit}")

    for clave in copias:
        regenerar_contenido(clave)
        minificar_activos_web(clave)
        if not opciones.sin_librerias:
            instalar_librerias(clave)
        archivos = sorted(archivos_del_paquete(clave), key=lambda a: a[1])
        verificar_paquete(clave, archivos)
        if not opciones.sin_zip:
            destino = crear_zip(clave, opciones.version, archivos)
            print(f"[{clave}] {destino} ({destino.stat().st_size / 1024 ** 2:.0f} MB)\n")
        else:
            print(f"[{clave}] Área de trabajo verificada y lista para pruebas.\n")

    if not opciones.sin_zip:
        zips = sorted(SALIDA.glob("*.zip"))
        (SALIDA / "SHA256SUMS.txt").write_text("".join(f"{huella(z)}  {z.name}\n" for z in zips), encoding="utf-8")
        print(f"Listo. Huellas en {SALIDA / 'SHA256SUMS.txt'}")
    else:
        print("Listo. Áreas de trabajo preparadas sin generar paquetes ZIP.")


if __name__ == "__main__":
    main()

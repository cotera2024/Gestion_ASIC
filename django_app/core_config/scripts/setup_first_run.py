import getpass
import os
import sys
import secrets
import subprocess
import time
import json
import shutil
import sqlite3
import string
import tempfile
import threading
import traceback
import zipfile
from pathlib import Path
from cryptography.fernet import Fernet

IS_WINDOWS = sys.platform.startswith("win")
CURRENT_USER = getpass.getuser()

BASE_PROJECT = Path(__file__).resolve().parent.parent.parent.parent

DJANGO_APP_DIR = BASE_PROJECT / "django_app"
DATA_BASE_DIR = BASE_PROJECT / "DataBase"
MARIADB_DIR = DATA_BASE_DIR / "mariadb_portable"
SOCKET_PATH = f"/tmp/mysql_asic_{CURRENT_USER}.sock"

MARIADB_LINUX_TAR = "mariadb-12.3.3-linux-systemd-x86_64.tar.gz"
MARIADB_LINUX_TAR_PATH = DATA_BASE_DIR / MARIADB_LINUX_TAR

MARIADB_WIN_ZIP = "mariadb-10.11.16-winx64.zip"
MARIADB_WIN_ZIP_PATH = DATA_BASE_DIR / MARIADB_WIN_ZIP

def log(msg, level="INFO"):
    print(f"[{level}] {msg}")

def _proteger_archivo(ruta):
    try:
        os.chmod(ruta, 0o600)
    except OSError:
        pass

def generar_env():
    dot_env = DJANGO_APP_DIR / ".env"
    if dot_env.exists():
        log("[OK] .env ya existe. Cargando variables...")
        _proteger_archivo(dot_env)
        with open(dot_env, encoding="utf-8") as f:
            for line in f:
                if "=" in line and not line.startswith("#"):
                    key, value = line.strip().split("=", 1)
                    os.environ[key.lstrip("\ufeff")] = value
        return

    log("Generando .env con claves únicas...")
    crypto_key = Fernet.generate_key().decode()
    db_root_pass = "AsicRoot_" + secrets.token_urlsafe(24)
    db_user = "AsicUser_" + secrets.token_urlsafe(20)
    db_user_pass = "AsicPass_" + secrets.token_urlsafe(32)
    secret_key = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(50))

    with os.fdopen(os.open(dot_env, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(f"CRYPTO_KEY={crypto_key}\n")
        f.write(f"DB_PASSWORD_ROOT={db_root_pass}\n")
        f.write(f"DB_USER={db_user}\n")
        f.write(f"DB_USER_PASSWORD={db_user_pass}\n")
        f.write(f"SECRET_KEY={secret_key}\n")

    log("[OK] .env creado exitosamente.")

    with open(dot_env, encoding="utf-8") as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                key, value = line.strip().split("=", 1)
                os.environ[key] = value

def descomprimir_y_renombrar():
    if IS_WINDOWS:
        if MARIADB_LINUX_TAR_PATH.exists():
            log(f"Detectado Windows. Eliminando paquete de Linux ({MARIADB_LINUX_TAR}) para liberar ~490MB...")
            try:
                MARIADB_LINUX_TAR_PATH.unlink()
            except Exception:
                pass
    else:
        if MARIADB_WIN_ZIP_PATH.exists():
            log(f"Detectado Linux. Eliminando paquete de Windows ({MARIADB_WIN_ZIP}) para liberar ~90MB...")
            try:
                MARIADB_WIN_ZIP_PATH.unlink()
            except Exception:
                pass

    check_bin = "mysqld.exe" if IS_WINDOWS else "mysql"
    if MARIADB_DIR.exists() and (MARIADB_DIR / "bin" / check_bin).exists():
        log("[OK] La carpeta mariadb_portable ya existe y parece completa.")
        return

    if MARIADB_DIR.exists():
        log("La carpeta mariadb_portable existe pero está incompleta. Eliminando...", "WARNING")
        shutil.rmtree(MARIADB_DIR, ignore_errors=True)

    if IS_WINDOWS:
        if not MARIADB_WIN_ZIP_PATH.exists():
            log(f"No se encuentra el archivo {MARIADB_WIN_ZIP} en {DATA_BASE_DIR}", "ERROR")
            log("Por favor, descargue MariaDB ZIP para Windows y colóquelo en DataBase/", "ERROR")
            sys.exit(1)
        log(f"Descomprimiendo {MARIADB_WIN_ZIP} (Windows x64)...")
        try:
            with zipfile.ZipFile(MARIADB_WIN_ZIP_PATH, 'r') as zip_ref:
                zip_ref.extractall(DATA_BASE_DIR)
        except Exception as e:
            log(f"Error al descomprimir {MARIADB_WIN_ZIP}: {e}", "ERROR")
            sys.exit(1)
    else:
        if not MARIADB_LINUX_TAR_PATH.exists():
            log(f"No se encuentra el archivo {MARIADB_LINUX_TAR} en {DATA_BASE_DIR}", "ERROR")
            log("Por favor, descargue MariaDB TAR.GZ para Linux y colóquelo en DataBase/", "ERROR")
            sys.exit(1)
        log(f"Descomprimiendo {MARIADB_LINUX_TAR} (Linux x86_64)...")
        try:
            subprocess.run(["tar", "-xzvf", str(MARIADB_LINUX_TAR_PATH), "-C", str(DATA_BASE_DIR)], check=True)
        except subprocess.CalledProcessError:
            log("Error al descomprimir el archivo.", "ERROR")
            sys.exit(1)

    extracted = None
    for item in DATA_BASE_DIR.glob("mariadb-*"):
        if item.is_dir() and item != MARIADB_DIR:
            extracted = item
            break
    if not extracted:
        log("No se encontró la carpeta extraída de MariaDB.", "ERROR")
        sys.exit(1)

    log(f"   Renombrando {extracted.name} a mariadb_portable...")
    extracted.rename(MARIADB_DIR)
    podar_mariadb_portable(MARIADB_DIR)
    log("[OK] Archivos descomprimidos, podados y renombrados correctamente.")

_MARIADB_DIRS_SOBRANTES = ("mariadb-test", "mysql-test", "sql-bench", "include", "man", "docs")
_MARIADB_PLUGINS_SOBRANTES = (
    "ha_rocksdb", "ha_duckdb", "ha_mroonga", "ha_connect", "ha_spider",
    "ha_oqgraph", "ha_federated", "ha_federatedx", "ha_videx", "ha_sphinx",
    "ha_s3", "ha_archive", "ha_blackhole", "ha_example", "handlersocket",
    "func_test", "test_versioning", "type_test", "wsrep_info",
)
_MARIADB_BINS_SOBRANTES = (
    "mariadb-backup", "mariabackup", "mariadb-ldb", "mariadb-test", "mysqltest",
    "mariadb-client-test", "mysql_client_test", "mariadb-test-embedded", "mysqltest_embedded",
    "mariadb-slap", "mysqlslap", "mariadb-binlog", "mysqlbinlog",
    "mariadb-import", "mysqlimport", "sst_dump",
    "aria_chk", "aria_dump_log", "aria_ftdump", "aria_pack", "aria_read_log", "aria_s3_copy",
    "myisamchk", "myisam_ftdump", "myisamlog", "myisampack",
)
_MARIADB_LIBS_SOBRANTES = (
    "libmariadbclient.a", "libmysqlservices.a", "libgalera_smm.so", "galera", "pkgconfig",
)

def podar_mariadb_portable(mariadb_dir: Path):
    """Elimina pruebas, cabeceras, motores opcionales y utilidades no usadas (Linux y Windows)."""
    if not mariadb_dir.is_dir():
        return
    eliminados = 0
    for nombre in _MARIADB_DIRS_SOBRANTES:
        ruta = mariadb_dir / nombre
        if ruta.exists():
            shutil.rmtree(ruta, ignore_errors=True)
            eliminados += 1

    plugin_dir = mariadb_dir / "lib" / "plugin"
    if plugin_dir.is_dir():
        for base in _MARIADB_PLUGINS_SOBRANTES:
            for ext in (".so", ".dll", ".pdb"):
                ruta = plugin_dir / f"{base}{ext}"
                if ruta.exists() or ruta.is_symlink():
                    try:
                        ruta.unlink()
                        eliminados += 1
                    except OSError:
                        pass

    lib_dir = mariadb_dir / "lib"
    if lib_dir.is_dir():
        for nombre in _MARIADB_LIBS_SOBRANTES:
            ruta = lib_dir / nombre
            if ruta.is_dir() and not ruta.is_symlink():
                shutil.rmtree(ruta, ignore_errors=True)
                eliminados += 1
            elif ruta.exists() or ruta.is_symlink():
                try:
                    ruta.unlink()
                    eliminados += 1
                except OSError:
                    pass

    bin_dir = mariadb_dir / "bin"
    if bin_dir.is_dir():
        for base in _MARIADB_BINS_SOBRANTES:
            for ext in ("", ".exe", ".pdb"):
                ruta = bin_dir / f"{base}{ext}"
                if ruta.exists() or ruta.is_symlink():
                    try:
                        ruta.unlink()
                        eliminados += 1
                    except OSError:
                        pass

    if eliminados:
        log(f"   Poda portable de MariaDB completada ({eliminados} elementos no usados eliminados).")

def _ejecutar_sql(mysql_bin, conn_args, sql, usuario="root", clave=None):
    entorno = os.environ.copy()
    entorno.pop("MYSQL_PWD", None)
    if clave:
        entorno["MYSQL_PWD"] = clave
    extra = {"creationflags": subprocess.CREATE_NO_WINDOW} if IS_WINDOWS else {}
    return subprocess.run(
        [mysql_bin, "--no-defaults", "-u", usuario] + conn_args,
        input=sql, capture_output=True, text=True, env=entorno, **extra
    )

def _detener_mariadb_residual():
    pid_file = MARIADB_DIR / "mariadb.pid"
    try:
        os.kill(int(pid_file.read_text().strip()), 15)
        time.sleep(2)
    except (OSError, ValueError):
        pass

def configurar_mariadb():
    descomprimir_y_renombrar()

    if not MARIADB_DIR.exists():
        log(f"No se encuentra {MARIADB_DIR}", "ERROR")
        sys.exit(1)

    if not IS_WINDOWS:
        for folder in ["bin", "scripts"]:
            fpath = MARIADB_DIR / folder
            if fpath.exists():
                for item in fpath.glob("*"):
                    if item.is_file():
                        try:
                            item.chmod(item.stat().st_mode | 0o755)
                        except Exception:
                            pass

    if not (MARIADB_DIR / "data" / "mysql").exists():
        log("Inicializando directorio data...")
        os.chdir(MARIADB_DIR)
        (MARIADB_DIR / "data").mkdir(parents=True, exist_ok=True)
        if IS_WINDOWS:
            install_bin = next(
                (MARIADB_DIR / "bin" / n for n in ("mariadb-install-db.exe", "mysql_install_db.exe") if (MARIADB_DIR / "bin" / n).exists()),
                MARIADB_DIR / "bin" / "mysql_install_db.exe"
            )
            datadir_str = str((MARIADB_DIR / "data").resolve())
            extra = {"creationflags": subprocess.CREATE_NO_WINDOW}
            ret = subprocess.run([str(install_bin), f"--datadir={datadir_str}"], capture_output=True, text=True, **extra)
        else:
            install_script = "scripts/mariadb-install-db" if (MARIADB_DIR / "scripts" / "mariadb-install-db").exists() else "scripts/mysql_install_db"
            ret = subprocess.run(
                [install_script, "--datadir=./data", "--basedir=.", "--user", CURRENT_USER],
                capture_output=True, text=True
            )
        if ret.returncode != 0:
            log("Falló inicialización de base de datos. Log:", "ERROR")
            log(ret.stderr or ret.stdout, "ERROR")
            sys.exit(1)
        log("[OK] Directorio data inicializado correctamente.")
    else:
        log("[OK] Directorio data ya inicializado.")

    (MARIADB_DIR / "tmp").mkdir(exist_ok=True)

    from leer_config import base_de_otra_copia
    if base_de_otra_copia(3307, MARIADB_DIR):
        log("Otra copia del Sistema ASIC está usando la base de datos (puerto 3307). Ciérrela e intente de nuevo.", "ERROR")
        sys.exit(1)

    if IS_WINDOWS:
        mysqladmin_bin = next((str(MARIADB_DIR / "bin" / n) for n in ("mariadb-admin.exe", "mysqladmin.exe") if (MARIADB_DIR / "bin" / n).exists()), str(MARIADB_DIR / "bin" / "mysqladmin.exe"))
        mysql_bin = next((str(MARIADB_DIR / "bin" / n) for n in ("mariadb.exe", "mysql.exe") if (MARIADB_DIR / "bin" / n).exists()), str(MARIADB_DIR / "bin" / "mysql.exe"))
        server_bin = next((str(MARIADB_DIR / "bin" / n) for n in ("mariadbd.exe", "mysqld.exe") if (MARIADB_DIR / "bin" / n).exists()), str(MARIADB_DIR / "bin" / "mysqld.exe"))

        is_running = False
        extra = {"creationflags": subprocess.CREATE_NO_WINDOW}
        try:
            subprocess.run([mysqladmin_bin, "--no-defaults", "-h", "127.0.0.1", "-P", "3307", "ping"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, **extra)
            log("[OK] MariaDB ya está en ejecución en puerto 3307.")
            is_running = True
        except Exception:
            pass

        if not is_running:
            _detener_mariadb_residual()
            log("Iniciando servidor MariaDB en Windows (Puerto 3307)...")
            os.chdir(MARIADB_DIR)
            boot_log_file = MARIADB_DIR / "mariadb_boot.log"
            datadir_str = str((MARIADB_DIR / "data").resolve())
            basedir_str = str(MARIADB_DIR.resolve())
            tmpdir_str = str((MARIADB_DIR / "tmp").resolve())
            pid_str = str((MARIADB_DIR / "mariadb.pid").resolve())
            with open(boot_log_file, "w", encoding="utf-8", errors="replace") as boot_log_fd:
                subprocess.Popen([server_bin,
                                  "--no-defaults",
                                  f"--basedir={basedir_str}",
                                  f"--datadir={datadir_str}",
                                  f"--pid-file={pid_str}",
                                  "--port=3307",
                                  "--bind-address=127.0.0.1",
                                  f"--tmpdir={tmpdir_str}",
                                  "--innodb_buffer_pool_size=256M",
                                  "--max_connections=30"],
                                 stdout=boot_log_fd, stderr=subprocess.STDOUT, **extra)

        log("Esperando a que el servidor esté listo...")
        for i in range(30):
            try:
                subprocess.run([mysqladmin_bin, "--no-defaults", "-h", "127.0.0.1", "-P", "3307", "ping"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, **extra)
                log(f"[OK] Servidor listo tras {i+1} segundos.")
                break
            except Exception:
                time.sleep(1)
        else:
            log("No se pudo iniciar MariaDB en Windows tras 30 segundos.", "ERROR")
            boot_log_file = MARIADB_DIR / "mariadb_boot.log"
            if boot_log_file.exists():
                try:
                    with open(boot_log_file, encoding="utf-8", errors="replace") as f:
                        lines = f.readlines()
                        log("Últimas líneas de mariadb_boot.log:", "ERROR")
                        for line in lines[-20:]:
                            log("   " + line.strip(), "ERROR")
                except Exception:
                    pass
            sys.exit(1)

    else:
        mysqladmin_bin = str(MARIADB_DIR / "bin" / "mariadb-admin")
        if not (MARIADB_DIR / "bin" / "mariadb-admin").exists():
            mysqladmin_bin = str(MARIADB_DIR / "bin" / "mysqladmin")
        mysql_bin = str(MARIADB_DIR / "bin" / "mysql")
        server_bin = "./bin/mariadbd" if (MARIADB_DIR / "bin" / "mariadbd").exists() else "./bin/mysqld"

        is_running = False
        if os.path.exists(SOCKET_PATH):
            try:
                subprocess.run([mysqladmin_bin, "--no-defaults", "ping", f"--socket={SOCKET_PATH}"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
                log("[OK] MariaDB ya está en ejecución.")
                is_running = True
            except Exception:
                try:
                    os.remove(SOCKET_PATH)
                except OSError:
                    pass

        if not is_running:
            _detener_mariadb_residual()
            if os.path.exists(SOCKET_PATH):
                try:
                    os.remove(SOCKET_PATH)
                except OSError:
                    pass

            log("Iniciando servidor MariaDB...")
            os.chdir(MARIADB_DIR)
            boot_log_file = MARIADB_DIR / "mariadb_boot.log"
            boot_log_fd = open(boot_log_file, "w")
            subprocess.Popen([server_bin,
                              "--no-defaults",
                              "--basedir=.",
                              "--datadir=./data",
                              "--pid-file=./mariadb.pid",
                              "--socket", SOCKET_PATH,
                              "--port", "3307",
                              "--bind-address", "127.0.0.1",
                              "--tmpdir=/tmp"],
                             stdout=boot_log_fd, stderr=subprocess.STDOUT)

        log("Esperando a que el servidor esté listo...")
        for i in range(30):
            if os.path.exists(SOCKET_PATH):
                log(f"[OK] Servidor listo tras {i+1} segundos.")
                break
            time.sleep(1)
        else:
            log("No se pudo iniciar MariaDB (socket no creado).", "ERROR")
            boot_log_file = MARIADB_DIR / "mariadb_boot.log"
            if boot_log_file.exists():
                with open(boot_log_file) as f:
                    lines = f.readlines()
                    log("Últimas líneas de mariadb_boot.log:", "ERROR")
                    for line in lines[-20:]:
                        log("   " + line.strip(), "ERROR")
            sys.exit(1)

    db_root_pass = os.environ.get("DB_PASSWORD_ROOT")
    db_user = os.environ.get("DB_USER")
    db_user_pass = os.environ.get("DB_USER_PASSWORD")

    conn_args = ["-h", "127.0.0.1", "-P", "3307"] if IS_WINDOWS else ["--socket", SOCKET_PATH]

    log("Estableciendo contraseña de root...")
    sql_root = (
        f"CREATE USER IF NOT EXISTS 'root'@'127.0.0.1' IDENTIFIED BY '{db_root_pass}'; "
        f"ALTER USER IF EXISTS 'root'@'localhost' IDENTIFIED BY '{db_root_pass}'; "
        f"ALTER USER IF EXISTS 'root'@'127.0.0.1' IDENTIFIED BY '{db_root_pass}'; "
        f"ALTER USER IF EXISTS 'root'@'::1' IDENTIFIED BY '{db_root_pass}'; "
        f"GRANT ALL PRIVILEGES ON *.* TO 'root'@'localhost' WITH GRANT OPTION; "
        f"GRANT ALL PRIVILEGES ON *.* TO 'root'@'127.0.0.1' WITH GRANT OPTION; "
        "FLUSH PRIVILEGES;"
    )
    usuario_inicial = "root" if IS_WINDOWS else CURRENT_USER
    res = _ejecutar_sql(mysql_bin, conn_args, sql_root, usuario=usuario_inicial)
    if res.returncode != 0:
        res = _ejecutar_sql(mysql_bin, conn_args, sql_root, clave=db_root_pass)
    if res.returncode != 0:
        log("No se pudo establecer la contraseña de root.", "ERROR")
        log(res.stderr, "ERROR")
        sys.exit(1)
    log("[OK] Contraseña de root establecida.")

    log("Eliminando usuarios anónimos y la base de pruebas...")
    res = _ejecutar_sql(mysql_bin, conn_args, "DELETE FROM mysql.global_priv WHERE User=''; DROP DATABASE IF EXISTS test; FLUSH PRIVILEGES;", clave=db_root_pass)
    if res.returncode != 0:
        log("No se pudieron eliminar los usuarios anónimos.", "ERROR")
        log(res.stderr, "ERROR")
        sys.exit(1)

    log("Creando base de datos hospital_db...")
    sql_db = "CREATE DATABASE IF NOT EXISTS hospital_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
    result = _ejecutar_sql(mysql_bin, conn_args, sql_db, clave=db_root_pass)
    if result.returncode != 0:
        log("No se pudo crear la base de datos.", "ERROR")
        log(result.stderr, "ERROR")
        sys.exit(1)
    log("[OK] Base de datos creada.")

    log("Creando usuario de Django (localhost + 127.0.0.1)...")
    sql_users = (
        f"CREATE USER IF NOT EXISTS '{db_user}'@'localhost' IDENTIFIED BY '{db_user_pass}'; "
        f"CREATE USER IF NOT EXISTS '{db_user}'@'127.0.0.1' IDENTIFIED BY '{db_user_pass}'; "
        f"GRANT ALL PRIVILEGES ON hospital_db.* TO '{db_user}'@'localhost'; "
        f"GRANT ALL PRIVILEGES ON hospital_db.* TO '{db_user}'@'127.0.0.1'; "
        f"FLUSH PRIVILEGES;"
    )
    result = _ejecutar_sql(mysql_bin, conn_args, sql_users, clave=db_root_pass)
    if result.returncode != 0:
        log("No se pudo configurar el usuario y privilegios.", "ERROR")
        log(result.stderr, "ERROR")
        sys.exit(1)
    log("[OK] Usuario creado con privilegios completos por Socket y TCP.")

    active_archive = MARIADB_WIN_ZIP_PATH if IS_WINDOWS else MARIADB_LINUX_TAR_PATH
    if active_archive.exists():
        log(f"Eliminando instalador comprimido {active_archive.name} para liberar espacio...")
        try:
            active_archive.unlink()
            log("[OK] Archivo comprimido eliminado exitosamente.")
        except Exception as e:
            log(f"No se pudo eliminar el archivo comprimido: {e}", "WARNING")

    log("MariaDB configurado correctamente y servidor activo.\n")

def detener_mariadb_instalacion():
    from django.db import connections
    connections.close_all()
    nombres = ("mariadb-admin", "mysqladmin", "mariadb-admin.exe", "mysqladmin.exe")
    admin = next((MARIADB_DIR / "bin" / n for n in nombres if (MARIADB_DIR / "bin" / n).exists()), None)
    if admin is None:
        return
    entorno = os.environ.copy()
    entorno["MYSQL_PWD"] = os.environ.get("DB_PASSWORD_ROOT", "")
    conexion = ["-h", "127.0.0.1", "-P", "3307"] if IS_WINDOWS else [f"--socket={SOCKET_PATH}"]
    extra = {"creationflags": subprocess.CREATE_NO_WINDOW} if IS_WINDOWS else {}
    res = subprocess.run([str(admin), "--no-defaults", "-u", "root"] + conexion + ["shutdown"],
                         capture_output=True, text=True, env=entorno, **extra)
    if res.returncode != 0:
        log(f"No se pudo apagar MariaDB tras instalar: {res.stderr.strip()}", "WARNING")

def limpiar_para_sqlite():
    if MARIADB_DIR.exists():
        log("Eliminando carpeta mariadb_portable (no necesaria en modo SQLite)...")
        shutil.rmtree(MARIADB_DIR, ignore_errors=True)
    if MARIADB_LINUX_TAR_PATH.exists():
        log("Eliminando archivo .tar.gz de MariaDB...")
        try:
            MARIADB_LINUX_TAR_PATH.unlink()
        except Exception:
            pass
    if MARIADB_WIN_ZIP_PATH.exists():
        log("Eliminando archivo .zip de MariaDB...")
        try:
            MARIADB_WIN_ZIP_PATH.unlink()
        except Exception:
            pass
    for item in DATA_BASE_DIR.glob("mariadb-*"):
        if item.is_dir():
            shutil.rmtree(item, ignore_errors=True)
    log("[OK] Limpieza completada.\n")

def ejecutar_migraciones():
    log("Ejecutando migraciones de Django...")
    sys.path.insert(0, str(DJANGO_APP_DIR))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'asic_core.settings')
    try:
        import django
        django.setup()
        from django.core.management import call_command
        call_command("migrate", interactive=False, verbosity=1)
        log("[OK] Migraciones aplicadas correctamente.\n")
    except Exception as e:
        log(f"Error en migraciones: {e}", "ERROR")
        sys.exit(1)

def crear_superusuario():
    log("Creando superusuario de Django...")
    sys.path.insert(0, str(DJANGO_APP_DIR))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'asic_core.settings')
    try:
        import django
        django.setup()
        from django.contrib.auth import get_user_model
        User = get_user_model()
        if User.objects.filter(is_superuser=True).exists():
            log("[OK] Superusuario ya existe.")
            return
        username = "admin_" + secrets.token_urlsafe(8)
        User.objects.create_superuser(username, "admin@localhost", None)
        log("[OK] Cuenta interna creada.")
    except Exception as e:
        log(f"Error creando superusuario: {e}", "ERROR")
        sys.exit(1)

def verificar_requisitos(modo):
    problemas = []
    for carpeta in (DJANGO_APP_DIR / "core_config" / "data", DATA_BASE_DIR, DJANGO_APP_DIR / "media"):
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=carpeta):
                pass
        except OSError:
            problemas.append(f"Sin permiso de escritura en {carpeta}. Mueva el sistema a una carpeta propia del usuario.")

    if modo == "mariadb" and not (MARIADB_DIR / "bin").exists():
        paquete = MARIADB_WIN_ZIP_PATH if IS_WINDOWS else MARIADB_LINUX_TAR_PATH
        necesario = (paquete.stat().st_size * 4 if paquete.exists() else 0) + 1024 ** 3
    else:
        necesario = 500 * 1024 ** 2
    try:
        libre = shutil.disk_usage(BASE_PROJECT).free
        if libre < necesario:
            problemas.append(f"Falta espacio en disco: hay {libre / 1024 ** 3:.1f} GB libres y se necesitan {necesario / 1024 ** 3:.1f} GB.")
    except OSError:
        pass

    if modo == "sqlite" and not problemas:
        prueba = DATA_BASE_DIR / ".prueba_wal.sqlite3"
        try:
            conexion = sqlite3.connect(prueba)
            resultado = conexion.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            conexion.close()
            if resultado.lower() != "wal":
                problemas.append("Esta carpeta no admite la base de datos (¿carpeta de red o disco externo?). Mueva el sistema a un disco local.")
        except sqlite3.Error:
            problemas.append("No se pudo crear la base de datos en esta carpeta. Mueva el sistema a un disco local.")
        finally:
            for sufijo in ("", "-wal", "-shm"):
                Path(f"{prueba}{sufijo}").unlink(missing_ok=True)

    if problemas:
        for problema in problemas:
            log(problema, "ERROR")
        raise RuntimeError(" ".join(problemas))

def leer_modo_operacion():
    config_file = DJANGO_APP_DIR / "core_config" / "data" / "system_config.json"
    if not config_file.exists():
        log("No se pudo determinar el modo de operación. Continuando...", "WARNING")
        return "mariadb"

    with open(config_file, encoding="utf-8") as f:
        config = json.load(f)
    modo_db = config.get("modo_db")
    if modo_db in ["sqlite", "mariadb"]:
        modo = modo_db
    else:
        optim = config.get("optimizacion", "disabled")
        multi = config.get("multiusuarios", "enabled")
        modo = "sqlite" if optim == "enabled" and multi == "disabled" else "mariadb"
    log(f"Modo de operación: {'Optimizado (SQLite)' if modo == 'sqlite' else 'Completo (MariaDB)'}")
    return modo

def inicializar_sistema():
    print("\n" + "="*60)
    print("       CONFIGURANDO SISTEMA ASIC")
    print("="*60)

    try:
        print("\n[1/6] Preparando entorno de seguridad...")
        generar_env()

        print("\n[2/6] Optimizando componentes del sistema...")
        modo = leer_modo_operacion()
        verificar_requisitos(modo)

        if modo == "mariadb":
            print("\n[3/6] Configurando MariaDB (esto puede tomar unos segundos)...")
            configurar_mariadb()
        else:
            print("\n[3/6] Modo SQLite: no requiere servidor de base de datos.")

        print("\n[4/6] Construyendo estructura de base de datos...")
        ejecutar_migraciones()

        print("\n[5/6] Configurando acceso administrativo...")
        crear_superusuario()

        print("\n[6/6] Finalizando...")
        if modo == "mariadb":
            detener_mariadb_instalacion()
        else:
            limpiar_para_sqlite()

        print("\n" + "="*60)
        print("SISTEMA ASIC LISTO PARA USAR")
        print("="*60 + "\n")
    except Exception as e:
        print("\n" + "="*60)
        print("ERROR DURANTE LA CONFIGURACIÓN")
        print("="*60)
        print(f"Motivo: {str(e)}")
        traceback.print_exc()
        print("="*60 + "\n")
        if threading.current_thread() is threading.main_thread() and sys.stdin and sys.stdin.isatty():
            input("Presione Enter para salir...")
        raise

if __name__ == "__main__":
    inicializar_sistema()

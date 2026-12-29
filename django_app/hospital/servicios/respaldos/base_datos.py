from pathlib import Path
import hmac
import logging
import os
import platform
import shutil
import subprocess

from django.conf import settings
from django.db import connections

from hospital.nucleo.json_rapido import cargar_json_archivo

from hospital.servicios.respaldos.cifrado import calculate_sha256
from hospital.servicios.respaldos.entorno import BASE_DIR

logger = logging.getLogger(__name__)


DB_CONF = settings.DATABASES["default"]
DB_ENGINE = DB_CONF.get("ENGINE", "")
DB_NAME = DB_CONF["NAME"]
DB_USER = DB_CONF.get("USER", "")
DB_PASSWORD = DB_CONF.get("PASSWORD", "")
DB_HOST = DB_CONF.get("HOST", "")
DB_PORT = DB_CONF.get("PORT", "")


def es_modo_sqlite():
    try:
        cfg_file = BASE_DIR / "core_config" / "data" / "system_config.json"
        if cfg_file.exists():
            with open(cfg_file, "r", encoding="utf-8") as f:
                data = cargar_json_archivo(f)
                modo_db = str(data.get("modo_db", "")).lower()
                opt = str(data.get("optimizacion", "")).lower() in ["enabled", "true", "1", "yes"]
                multi = str(data.get("multiusuarios", "")).lower() in ["enabled", "true", "1", "yes"]
                if modo_db == "sqlite" or (opt and not multi):
                    return True
                if modo_db == "mariadb" or multi:
                    engine = settings.DATABASES.get("default", {}).get("ENGINE", "")
                    return "sqlite" in engine
    except Exception as e:
        logger.debug(f"Error leyendo system_config.json en es_modo_sqlite: {e}")

    engine = settings.DATABASES.get("default", {}).get("ENGINE", "")
    return "sqlite" in engine


class _IsSqliteProxy:
    def __bool__(self):
        return es_modo_sqlite()
    def __repr__(self):
        return str(es_modo_sqlite())
    def __str__(self):
        return str(es_modo_sqlite())


IS_SQLITE = _IsSqliteProxy()


def get_sqlite_db_path():
    db_name = settings.DATABASES.get("default", {}).get("NAME")
    if db_name and "sqlite" in str(db_name).lower():
        return str(db_name)
    cand = BASE_DIR.parent / "DataBase" / "db_optimized.sqlite3"
    if cand.exists():
        return str(cand)
    return str(db_name or cand)


DB_ROOT_USER = getattr(settings, 'DB_ROOT_USER', '') or os.getenv('DB_ROOT_USER', 'root')
DB_ROOT_PASSWORD = getattr(settings, 'DB_ROOT_PASSWORD', '') or os.getenv('DB_PASSWORD_ROOT', '') or os.getenv('DB_ROOT_PASSWORD', '')
MARIADB_BIN_PATH = getattr(settings, "MARIADB_BIN_PATH", None)


def find_db_binaries():
    if es_modo_sqlite():
        return "", ""
    if MARIADB_BIN_PATH:
        base = Path(MARIADB_BIN_PATH)
    else:
        base = BASE_DIR.parent / "DataBase" / "mariadb_portable" / "bin"
    if platform.system() == "Windows":
        dump_names = ("mysqldump.exe", "mariadb-dump.exe")
        mysql_names = ("mysql.exe", "mariadb.exe")
    else:
        dump_names = ("mysqldump", "mariadb-dump")
        mysql_names = ("mysql", "mariadb")
    dump_bin = next((str(base / n) for n in dump_names if (base / n).exists()), None) or next((shutil.which(n) for n in dump_names if shutil.which(n)), None)
    mysql_bin = next((str(base / n) for n in mysql_names if (base / n).exists()), None) or next((shutil.which(n) for n in mysql_names if shutil.which(n)), None)
    return dump_bin or dump_names[0], mysql_bin or mysql_names[0]


MYSQLDUMP_BIN, MYSQL_BIN = find_db_binaries()


def conn_args():
    return [
        f"--user={DB_USER}",
        f"--host={DB_HOST}",
        f"--port={DB_PORT}",
        "--protocol=tcp"
    ]


def get_db_env():
    env = os.environ.copy()
    env["MYSQL_PWD"] = DB_PASSWORD
    return env


def root_conn_args():
    return [
        f"--user={DB_ROOT_USER}",
        f"--host={DB_HOST}",
        f"--port={DB_PORT}",
        "--protocol=tcp"
    ]


def get_root_db_env():
    env = os.environ.copy()
    env["MYSQL_PWD"] = DB_ROOT_PASSWORD
    return env


ES_WINDOWS = platform.system() == "Windows"
SIN_VENTANA = subprocess.CREATE_NO_WINDOW if ES_WINDOWS else 0


def _subproc_kwargs(**kwargs):
    if SIN_VENTANA:
        kwargs.setdefault("creationflags", SIN_VENTANA)
    return kwargs


def drop_and_create_db(db_target):
    try:
        cmd = [MYSQL_BIN] + root_conn_args() + ["-e", f"DROP DATABASE IF EXISTS `{db_target}`; CREATE DATABASE `{db_target}`;"]
        subprocess.run(cmd, env=get_root_db_env(), check=True, capture_output=True, **_subproc_kwargs())
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"Error en drop_and_create_db: {e.stderr.decode(errors='replace') if e.stderr else str(e)}")
        return False
    except Exception as e:
        logger.error(f"Excepción en drop_and_create_db: {str(e)}")
        return False


def grant_privileges_on_db(db_target):
    try:
        grant_cmd = [MYSQL_BIN] + root_conn_args() + [
            "-e",
            (
                f"GRANT ALL PRIVILEGES ON `{db_target}`.* TO '{DB_USER}'@'localhost'; "
                f"GRANT ALL PRIVILEGES ON `{db_target}`.* TO '{DB_USER}'@'127.0.0.1'; "
                "FLUSH PRIVILEGES;"
            ),
        ]
        subprocess.run(grant_cmd, env=get_root_db_env(), check=True, capture_output=True, **_subproc_kwargs())
        return True
    except Exception as e:
        logger.error(f"Error al otorgar privilegios: {e}")
        return False


def exportar_base_datos(output_sql_path, progress_callback=None):
    if es_modo_sqlite():
        import sqlite3
        if progress_callback:
            progress_callback(20, "Exportando base de datos SQLite...")
        db_path = get_sqlite_db_path()
        uri_sqlite = f"{Path(db_path).resolve().as_uri()}?mode=ro"
        conn = sqlite3.connect(uri_sqlite, uri=True, timeout=30.0)
        try:
            with open(output_sql_path, "w", encoding="utf-8") as f:
                for line in conn.iterdump():
                    f.write(f"{line}\n")
        finally:
            conn.close()
    else:
        if progress_callback:
            progress_callback(20, "Exportando DB MariaDB...")
        with open(output_sql_path, "wb") as f:
            subprocess.run(
                [MYSQLDUMP_BIN] + conn_args() + ["--single-transaction", "--quick", "--routines", "--triggers", DB_NAME],
                stdout=f,
                env=get_db_env(),
                check=True,
                **_subproc_kwargs(),
            )


def restaurar_base_datos(sql_path, tmp_dir, man_info=None, progress_callback=None):
    if man_info and isinstance(man_info, dict):
        sql_sha_esperado = man_info.get("sql_sha")
        if sql_sha_esperado:
            sql_sha_real = calculate_sha256(sql_path)
            if not hmac.compare_digest(str(sql_sha_real), str(sql_sha_esperado)):
                raise Exception("La firma de integridad del archivo SQL no coincide. El respaldo puede estar dañado.")
        engine_origen = man_info.get("db_engine")
        if engine_origen:
            engine_actual = "sqlite" if es_modo_sqlite() else "mariadb"
            if engine_origen.lower() != engine_actual.lower():
                raise Exception(
                    f"Incompatibilidad de motor de base de datos: el respaldo fue generado con '{engine_origen.upper()}', "
                    f"pero el sistema actualmente opera en modo '{engine_actual.upper()}'."
                )

    if es_modo_sqlite():
        import sqlite3
        sqlite_target = get_sqlite_db_path()
        if progress_callback:
            progress_callback(40, "Validando integridad SQLite (Temp DB)...")

        tmp_sqlite = os.path.join(tmp_dir, "verify_restore.sqlite3")
        if os.path.exists(tmp_sqlite):
            os.remove(tmp_sqlite)

        conn_tmp = sqlite3.connect(tmp_sqlite)
        try:
            conn_tmp.execute("PRAGMA foreign_keys = OFF;")
            with open(sql_path, "r", encoding="utf-8", errors="replace") as f_sql:
                conn_tmp.executescript(f_sql.read())
            conn_tmp.commit()

            cur = conn_tmp.cursor()
            cur.execute("PRAGMA integrity_check;")
            chk = cur.fetchone()
            if not chk or chk[0] != "ok":
                raise Exception(f"Fallo de integridad en respaldo SQLite: {chk}")

            cur.execute("SELECT count(*) FROM sqlite_master WHERE type='table';")
            t_count = cur.fetchone()
            if not t_count or t_count[0] == 0:
                raise Exception("El respaldo SQLite no contiene tablas válidas.")
        finally:
            conn_tmp.close()

        if progress_callback:
            progress_callback(55, "Creando respaldo de seguridad preventivo...")
        pre_restore_safety = os.path.join(tmp_dir, "pre_restore_safety.sqlite3")
        try:
            if os.path.exists(sqlite_target):
                shutil.copy2(sqlite_target, pre_restore_safety)
        except Exception as dump_err:
            logger.warning(f"No se pudo generar respaldo preventivo SQLite: {dump_err}")
            pre_restore_safety = None

        if progress_callback:
            progress_callback(65, "Reemplazando base de datos SQLite...")

        connections.close_all()
        try:
            shutil.copy2(tmp_sqlite, sqlite_target)
            for extra in ["-wal", "-shm"]:
                lingering = sqlite_target + extra
                if os.path.exists(lingering):
                    try:
                        os.remove(lingering)
                    except OSError:
                        pass

            conn_wal = sqlite3.connect(sqlite_target)
            conn_wal.execute("PRAGMA journal_mode=WAL;")
            conn_wal.execute("PRAGMA synchronous=NORMAL;")
            conn_wal.close()
            logger.info("Base de datos SQLite restaurada y optimizada en modo WAL.")
        except Exception as restore_err:
            logger.critical(f"FALLO RESTAURACIÓN SQLITE: {restore_err}. Ejecutando ROLLBACK...")
            if progress_callback:
                progress_callback(65, "Error en SQLite. Ejecutando ROLLBACK de emergencia...")
            if pre_restore_safety and os.path.exists(pre_restore_safety):
                shutil.copy2(pre_restore_safety, sqlite_target)
                logger.info("Rollback preventivo de SQLite ejecutado con éxito.")
            raise Exception(f"Error al restaurar SQLite (Rollback ejecutado): {restore_err}") from restore_err

    else:
        if progress_callback:
            progress_callback(40, "Validando integridad (Temp DB)...")
        # primero importamos en db_temp y se saca una copia por si acaso de la bd real antes de tocarla por si falla por x motivo se hace rollback
        db_temp = f"{DB_NAME}_temp"
        if not drop_and_create_db(db_temp):
            raise Exception("Fallo creando BD temporal.")
        if not grant_privileges_on_db(db_temp):
            raise Exception("No se pudieron otorgar permisos sobre la base temporal.")
        with open(sql_path, "rb") as inp:
            subprocess.run([MYSQL_BIN] + conn_args() + [db_temp], stdin=inp, env=get_db_env(), check=True, **_subproc_kwargs())

        if progress_callback:
            progress_callback(55, "Creando respaldo de seguridad previo...")
        pre_restore_sql = os.path.join(tmp_dir, "pre_restore_safety_backup.sql")
        try:
            with open(pre_restore_sql, "wb") as f_pre:
                subprocess.run([MYSQLDUMP_BIN] + conn_args() + [DB_NAME], stdout=f_pre, env=get_db_env(), check=True, **_subproc_kwargs())
        except Exception as dump_err:
            logger.warning(f"No se pudo generar respaldo preventivo de DB: {dump_err}")
            pre_restore_sql = None

        try:
            if progress_callback:
                progress_callback(60, "Reseteando DB Principal...")
            connections.close_all()
            if not drop_and_create_db(DB_NAME):
                raise Exception("Fallo crítico al resetear BD Principal.")
            if not grant_privileges_on_db(DB_NAME):
                raise Exception("No se pudieron otorgar permisos sobre la base principal.")
            if progress_callback:
                progress_callback(70, "Importando Base de Datos...")
            with open(sql_path, "rb") as f:
                subprocess.run([MYSQL_BIN] + conn_args() + [DB_NAME], stdin=f, env=get_db_env(), check=True, **_subproc_kwargs())
        except Exception as restore_err:
            logger.critical(f"FALLO RESTAURACIÓN PRINCIPAL: {restore_err}. Iniciando ROLLBACK de emergencia...")
            if progress_callback:
                progress_callback(65, "Error en BD Principal. Ejecutando ROLLBACK de emergencia...")
            rollback_ok = False
            if pre_restore_sql and os.path.exists(pre_restore_sql):
                try:
                    drop_and_create_db(DB_NAME)
                    grant_privileges_on_db(DB_NAME)
                    with open(pre_restore_sql, "rb") as f_rb:
                        subprocess.run([MYSQL_BIN] + conn_args() + [DB_NAME], stdin=f_rb, env=get_db_env(), check=True, **_subproc_kwargs())
                    rollback_ok = True
                    logger.info("Rollback de emergencia ejecutado exitosamente desde snapshot preventivo.")
                except Exception as rb_err:
                    logger.critical(f"FATAL: Falló el rollback desde snapshot preventivo: {rb_err}")

            if not rollback_ok:
                try:
                    drop_and_create_db(DB_NAME)
                    grant_privileges_on_db(DB_NAME)
                    pipe_dump = subprocess.Popen([MYSQLDUMP_BIN] + conn_args() + [db_temp], stdout=subprocess.PIPE, env=get_db_env(), **_subproc_kwargs())
                    subprocess.run([MYSQL_BIN] + conn_args() + [DB_NAME], stdin=pipe_dump.stdout, env=get_db_env(), check=True, **_subproc_kwargs())
                    pipe_dump.wait()
                    logger.info("Rollback de emergencia ejecutado exitosamente clonando desde db_temp.")
                except Exception as temp_rb_err:
                    logger.critical(f"FATAL: Falló también rescate desde db_temp: {temp_rb_err}")

            raise Exception(f"Error al restaurar Base de Datos principal (Rollback ejecutado): {restore_err}") from restore_err

        try:
            subprocess.run(
                [MYSQL_BIN] + root_conn_args() + ["-e", f"DROP DATABASE IF EXISTS `{db_temp}`;"],
                env=get_root_db_env(),
                capture_output=True,
                check=False,
                **_subproc_kwargs(),
            )
        except Exception:
            logger.warning("No se pudo eliminar la base de datos temporal %s", db_temp, exc_info=True)

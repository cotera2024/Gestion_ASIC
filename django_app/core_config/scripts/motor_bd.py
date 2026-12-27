import os
import signal
import subprocess
import time

from leer_config import base_de_otra_copia, leer_clave_root
from motor_red import puerto_abierto


def admin_db(db_dir, puerto_db, socket_db, es_windows, sin_ventana, *argumentos):
    binario = next(
        (db_dir / "bin" / n for n in ("mariadb-admin", "mysqladmin", "mariadb-admin.exe", "mysqladmin.exe") if (db_dir / "bin" / n).exists()),
        None,
    )
    if binario is None:
        return 1
    conexion = ["-h", "127.0.0.1", "-P", str(puerto_db)] if es_windows else [f"--socket={socket_db}"]
    entorno = os.environ.copy()
    entorno["MYSQL_PWD"] = leer_clave_root()
    return subprocess.run(
        [str(binario), "--no-defaults", "-u", "root"] + conexion + list(argumentos),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=entorno,
        creationflags=sin_ventana,
        timeout=20,
    ).returncode


def iniciar_mariadb(motor, db_dir, puerto_db, socket_db, es_windows, sin_ventana, error_cls):
    if base_de_otra_copia(puerto_db, db_dir):
        raise error_cls(f"Otra copia del Sistema ASIC está usando la base de datos (puerto {puerto_db}). Ciérrala e intenta de nuevo.")
    if admin_db(db_dir, puerto_db, socket_db, es_windows, sin_ventana, "ping") == 0:
        return
    servidor = next(
        (db_dir / "bin" / n for n in ("mariadbd", "mysqld", "mariadbd.exe", "mysqld.exe") if (db_dir / "bin" / n).exists()),
        None,
    )
    if servidor is None:
        raise error_cls(f"No se encontró MariaDB en:\n{db_dir}")
    (db_dir / "tmp").mkdir(exist_ok=True)
    entorno = motor._entorno()
    basedir_str = str(db_dir.resolve())
    datadir_str = str((db_dir / "data").resolve())
    pid_str = str((db_dir / "mariadb.pid").resolve())
    comando = [
        str(servidor),
        "--no-defaults",
        f"--basedir={basedir_str}",
        f"--datadir={datadir_str}",
        f"--port={puerto_db}",
        "--bind-address=127.0.0.1",
        f"--pid-file={pid_str}",
        f"--innodb_buffer_pool_size={entorno.get('INNODB_BUFFER_POOL_SIZE_MB', '512')}M",
        "--max_connections=50",
    ]
    if es_windows:
        tmpdir_str = str((db_dir / "tmp").resolve())
        comando.append(f"--tmpdir={tmpdir_str}")
    else:
        try:
            os.remove(socket_db)
        except OSError:
            pass
        for carpeta in ("bin", "scripts"):
            for binario in (db_dir / carpeta).glob("*"):
                try:
                    binario.chmod(binario.stat().st_mode | 0o755)
                except OSError:
                    pass
        comando += [f"--socket={socket_db}", "--tmpdir=/tmp"]
    proceso = motor._popen(comando, "mariadb", entorno, cwd=db_dir)
    for _ in range(60):
        if admin_db(db_dir, puerto_db, socket_db, es_windows, sin_ventana, "ping") == 0:
            return
        if proceso.poll() is not None:
            break
        time.sleep(0.5)
    raise error_cls(f"MariaDB no pudo iniciar.\n\n{motor._ultimas_lineas('mariadb')}")


def detener_mariadb(db_dir, puerto_db, socket_db, es_windows, sin_ventana):
    if admin_db(db_dir, puerto_db, socket_db, es_windows, sin_ventana, "shutdown") == 0:
        for _ in range(30):
            if not puerto_abierto(puerto_db):
                return
            time.sleep(0.5)
    try:
        pid = int((db_dir / "mariadb.pid").read_text().strip())
        os.kill(pid, signal.SIGTERM)
    except (OSError, ValueError):
        pass

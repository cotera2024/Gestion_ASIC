import os
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
DJANGO_APP_DIR = SCRIPTS_DIR.parent.parent
BASE_DIR = DJANGO_APP_DIR.parent
DATA_DIR = DJANGO_APP_DIR / "core_config" / "data"
LOG_DIR = DATA_DIR / "logs"
ES_WINDOWS = sys.platform.startswith("win")
SIN_VENTANA = subprocess.CREATE_NO_WINDOW if ES_WINDOWS else 0
ICONO = DJANGO_APP_DIR / "static" / "assets" / "favicon" / "android-chrome-512x512.png"
NOMBRE = "Sistema ASIC"


def _correr(script, *argumentos):
    return subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / script), *argumentos], cwd=DJANGO_APP_DIR, creationflags=SIN_VENTANA,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
    )


def avisar(mensaje):
    try:
        sys.path.insert(0, str(SCRIPTS_DIR))
        import qt_portable  # noqa: F401
        from PyQt5.QtWidgets import QApplication, QMessageBox
        aplicacion = QApplication.instance() or QApplication(sys.argv)  # noqa: F841
        QMessageBox.critical(None, NOMBRE, mensaje)
    except Exception:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_DIR / "panel.log", "a", encoding="utf-8") as registro:
            registro.write(f"{mensaje}\n")


def _texto_desktop():
    def citar(ruta):
        return '"' + re_escapar(str(ruta)) + '"'
    return (
        "[Desktop Entry]\nType=Application\n"
        f"Name={NOMBRE}\nComment=Gestión de recursos humanos\n"
        f"Exec={citar(sys.executable)} {citar(Path(__file__).resolve())}\n"
        f"Path={DJANGO_APP_DIR}\nIcon={ICONO}\nTerminal=false\nCategories=Office;\n"
    )


def re_escapar(texto):
    for caracter in ('\\', '"', '`', '$'):
        texto = texto.replace(caracter, "\\" + caracter)
    return texto


def _escribir_desktop(ruta):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(_texto_desktop(), encoding="utf-8")
    ruta.chmod(0o755)
    subprocess.run(["gio", "set", "-t", "string", str(ruta), "metadata::trusted", "true"], capture_output=True)


def _accesos_linux():
    _escribir_desktop(BASE_DIR / f"{NOMBRE}.desktop")
    _escribir_desktop(Path.home() / ".local" / "share" / "applications" / "sistema-asic.desktop")
    escritorio = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True).stdout.strip()
    if escritorio and escritorio != str(Path.home()) and Path(escritorio).is_dir():
        _escribir_desktop(Path(escritorio) / "sistema-asic.desktop")


def _accesos_windows():
    programa = BASE_DIR / f"{NOMBRE}.exe"
    if not programa.exists():
        return
    orden = (
        "$w = New-Object -ComObject WScript.Shell;"
        "foreach ($d in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {"
        " $a = $w.CreateShortcut((Join-Path $d 'Sistema ASIC.lnk'));"
        " $a.TargetPath = $env:ASIC_EXE; $a.WorkingDirectory = $env:ASIC_BASE; $a.IconLocation = $env:ASIC_EXE + ',0'; $a.Save() }"
    )
    powershell = Path(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    subprocess.run(
        [str(powershell), "-NoProfile", "-Command", orden], capture_output=True, creationflags=SIN_VENTANA, timeout=60,
        env={**os.environ, "ASIC_EXE": str(programa), "ASIC_BASE": str(BASE_DIR)},
    )


def crear_accesos():
    marca = DATA_DIR / ".accesos"
    try:
        if marca.exists() and marca.read_text(encoding="utf-8") == str(BASE_DIR):
            return
        _accesos_windows() if ES_WINDOWS else _accesos_linux()
        marca.write_text(str(BASE_DIR), encoding="utf-8")
    except (OSError, subprocess.SubprocessError):
        pass


def abrir_panel():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    registro = open(LOG_DIR / "panel.log", "ab")
    opciones = {"creationflags": SIN_VENTANA} if ES_WINDOWS else {"start_new_session": True}
    panel = subprocess.Popen(
        [sys.executable, str(SCRIPTS_DIR / "panel.py")], cwd=DJANGO_APP_DIR, stdout=registro, stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL, **opciones,
    )
    try:
        codigo = panel.wait(3)
    except subprocess.TimeoutExpired:
        return 0
    if codigo != 0:
        avisar(f"No se pudo abrir el panel. Detalles en:\n{LOG_DIR / 'panel.log'}")
    return codigo


def main():
    os.environ["PYTHONUTF8"] = "1"
    dependencias = _correr("leer_config.py", "dependencias")
    if dependencias.returncode != 0:
        avisar(f"Faltan archivos del sistema. Descomprima de nuevo el paquete completo.\n\n{dependencias.stdout}")
        return 1
    _correr("diagnostics.py")
    if _correr("leer_config.py", "listo").returncode != 0:
        if _correr("config_gui.py").returncode != 0:
            avisar("La instalación no terminó. Abra el sistema de nuevo: el asistente volverá a aparecer.")
            return 1
        if _correr("leer_config.py", "listo").returncode != 0:
            return 0
    crear_accesos()
    return abrir_panel()


if __name__ == "__main__":
    sys.exit(main())

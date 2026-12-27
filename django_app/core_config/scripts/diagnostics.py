import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

sys.path.insert(0, str(Path(__file__).resolve().parent))
from leer_config import CONFIG_FILE, escribir_atomico, leer_config  # noqa: E402

ES_WINDOWS = platform.system() == "Windows"
SIN_VENTANA = subprocess.CREATE_NO_WINDOW if ES_WINDOWS else 0
RAIZ_PROYECTO = Path(__file__).resolve().parents[3]

def _salida(comando, tiempo=6):
    try:
        return subprocess.run(
            comando, capture_output=True, text=True, timeout=tiempo, errors="replace", creationflags=SIN_VENTANA,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return ""

def _powershell(script):
    return _salida(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], tiempo=10)

def get_os_info():
    system = platform.system()
    version = platform.version()
    release = platform.release()
    os_name = system
    os_version = release

    if system == "Windows":
        partes = version.split(".")
        compilacion = int(partes[2]) if len(partes) > 2 and partes[2].isdigit() else 0
        if version.startswith("10.0"):
            os_version = "11" if compilacion >= 22000 else "10"
        else:
            os_version = release
        os_name = f"Windows {os_version}"
    elif system == "Linux":
        os_data = {}
        try:
            if hasattr(platform, "freedesktop_os_release"):
                os_data = platform.freedesktop_os_release()
            else:
                with open("/etc/os-release") as f:
                    for line in f:
                        if "=" in line:
                            k, v = line.strip().split("=", 1)
                            os_data[k] = v.strip('"')
        except Exception:
            pass

        if os_data:
            os_name = os_data.get("NAME", "Linux")
            os_version = os_data.get("VERSION_ID") or os_data.get("VERSION") or release
        else:
            os_name = "Linux"
            os_version = release
    elif system == "Darwin":
        os_name = "macOS"
        os_version = platform.mac_ver()[0] or release
    else:
        os_name = system
        os_version = release

    full_name = os_name if system == "Windows" else f"{os_name} {os_version}"
    return {"name": os_name, "version": os_version, "full": full_name}

def get_ram_gb():
    if PSUTIL_AVAILABLE:
        return psutil.virtual_memory().total / (1024 ** 3)
    if platform.system() == "Linux":
        try:
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        return int(line.split()[1]) / (1024 * 1024)
        except OSError:
            pass
    if ES_WINDOWS:
        import ctypes

        class Memoria(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + [
                (n, ctypes.c_ulonglong) for n in ("total", "libre", "pag_t", "pag_l", "vir_t", "vir_l", "ext")
            ]

        estado = Memoria()
        estado.dwLength = ctypes.sizeof(Memoria)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(estado)):
            return estado.total / (1024 ** 3)
    return 0

def get_cpu_cores():
    if hasattr(os, "sched_getaffinity"):
        return len(os.sched_getaffinity(0))
    return os.cpu_count() or 0

def get_cpu_ghz():
    if PSUTIL_AVAILABLE:
        try:
            frecuencia = psutil.cpu_freq()
            if frecuencia and (frecuencia.max or frecuencia.current):
                return round((frecuencia.max or frecuencia.current) / 1000, 2)
        except Exception:
            pass
    return 0

def get_disk_free_gb(path=None):
    try:
        return shutil.disk_usage(path or RAIZ_PROYECTO).free / (1024 ** 3)
    except OSError:
        return 0

def tipo_disco(path=None):
    path = str(path or RAIZ_PROYECTO)
    if platform.system() == "Linux":
        try:
            dispositivo = os.stat(path).st_dev
            bloque = Path(f"/sys/dev/block/{os.major(dispositivo)}:{os.minor(dispositivo)}").resolve()
            for candidato in [bloque, bloque.parent] + [Path(p).resolve() for p in bloque.glob("slaves/*")]:
                marca = candidato / "queue" / "rotational"
                if marca.exists():
                    return "hdd" if marca.read_text().strip() == "1" else "ssd"
        except (OSError, ValueError):
            pass
        return "desconocido"
    if ES_WINDOWS:
        letra = Path(path).drive.rstrip(":")
        salida = _powershell(f"(Get-Partition -DriveLetter {letra} | Get-Disk | Get-PhysicalDisk).MediaType").strip().upper()
        if "SSD" in salida:
            return "ssd"
        if "HDD" in salida:
            return "hdd"
    return "desconocido"

_SOFTWARE = re.compile(
    r"llvmpipe|softpipe|swrast|software|microsoft basic|remote display|virtualbox|vmware|vboxvideo|vmwgfx|svga|"
    r"qxl|virtio|cirrus|bochs|hyper-v|simpledrm|parallels|citrix",
    re.IGNORECASE,
)
_SOLO_SALIDA = re.compile(r"\bASPEED\b|\bMatrox\b|\bG200\b|\bAST\d", re.IGNORECASE)

def _clasificar_gpu(nombre, vram_mb=0):
    if nombre and (_SOFTWARE.search(nombre) or _SOLO_SALIDA.search(nombre)):
        return {"tipo": "software", "nombre": nombre, "vram_mb": 0}
    if nombre:
        return {"tipo": "real", "nombre": nombre, "vram_mb": vram_mb}
    return {"tipo": "desconocida", "nombre": "", "vram_mb": 0}

def _gpu_linux():
    if shutil.which("glxinfo"):
        salida = _salida(["glxinfo", "-B"])
        renderizador = re.search(r"OpenGL renderer string:\s*(.+)", salida)
        memoria = re.search(r"(?:Video memory|Dedicated video memory):\s*(\d+)\s*(MB|GB)", salida, re.IGNORECASE)
        if renderizador:
            vram = int(memoria.group(1)) * (1024 if memoria.group(2).upper() == "GB" else 1) if memoria else 0
            return _clasificar_gpu(renderizador.group(1).strip(), vram)
    if shutil.which("nvidia-smi"):
        salida = _salida(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"]).strip()
        if salida:
            nombre, _, memoria = salida.splitlines()[0].partition(",")
            return _clasificar_gpu(nombre.strip(), int(memoria.strip()) if memoria.strip().isdigit() else 0)
    if shutil.which("lspci"):
        for linea in _salida(["lspci"]).splitlines():
            if "VGA compatible controller" in linea or "3D controller" in linea or "Display controller" in linea:
                return _clasificar_gpu(linea.split(": ", 1)[-1].strip())
    for tarjeta in sorted(Path("/sys/class/drm").glob("card[0-9]")):
        try:
            controlador = (tarjeta / "device" / "driver").resolve().name
        except OSError:
            continue
        vram = 0
        memoria = tarjeta / "device" / "mem_info_vram_total"
        if memoria.exists():
            vram = int(memoria.read_text()) // (1024 * 1024)
        return _clasificar_gpu(controlador, vram)
    return _clasificar_gpu("")

def _gpu_windows():
    salida = _powershell(
        "Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM,Availability | ConvertTo-Json -Compress"
    )
    try:
        datos = json.loads(salida)
    except ValueError:
        return _clasificar_gpu("")
    adaptadores = datos if isinstance(datos, list) else [datos]
    clasificados = []
    for a in adaptadores:
        memoria = a.get("AdapterRAM") or 0
        vram = (memoria // (1024 * 1024)) if isinstance(memoria, int) and memoria > 0 else 0
        clasificados.append(_clasificar_gpu((a.get("Name") or "").strip(), vram))
    reales = [g for g in clasificados if g["tipo"] == "real"]
    return max(reales, key=lambda g: g["vram_mb"]) if reales else (clasificados[0] if clasificados else _clasificar_gpu(""))

def detectar_gpu():
    if ES_WINDOWS:
        return _gpu_windows()
    if platform.system() == "Linux":
        return _gpu_linux()
    return _clasificar_gpu("")

def hay_internet(tiempo=3):
    for direccion in (("1.1.1.1", 443), ("8.8.8.8", 53), ("9.9.9.9", 443)):
        try:
            socket.create_connection(direccion, timeout=tiempo).close()
            return True
        except OSError:
            continue
    return False

def describir_equipo():
    os_info = get_os_info()
    gpu = detectar_gpu()
    disco = tipo_disco()
    gpu_texto = {
        "real": f"{gpu['nombre']}" + (f" ({gpu['vram_mb']} MB)" if gpu["vram_mb"] else ""),
        "software": f"sin aceleración ({gpu['nombre']})",
        "desconocida": "no detectados",
    }[gpu["tipo"]]
    return {
        "ram": get_ram_gb(),
        "cores": get_cpu_cores(),
        "ghz": get_cpu_ghz(),
        "gpu": gpu["tipo"],
        "vram": gpu["vram_mb"],
        "gpu_texto": gpu_texto,
        "disco": disco,
        "disco_texto": {"ssd": "SSD", "hdd": "mecánico (HDD)", "desconocido": "tipo no detectado"}[disco],
        "os_name": os_info["name"],
        "os_full": os_info["full"],
    }

RAM_MINIMA_FLUIDA = 3.5
RAM_HOLGADA = 7.0

def recomendar_modo(equipo):
    ram, nucleos = equipo.get("ram") or 0, equipo.get("cores") or 0
    ghz, gpu = equipo.get("ghz") or 0, equipo.get("gpu", "desconocida")
    disco, internet = equipo.get("disco", "desconocido"), equipo.get("internet")

    dudas = []
    if not ram:
        dudas.append("La memoria RAM.")
    if not nucleos:
        dudas.append("Los núcleos del procesador.")
    if gpu == "desconocida":
        dudas.append("La tarjeta gráfica: los efectos visuales quedarán apagados.")
    if disco == "desconocido":
        dudas.append("El tipo de disco.")
    if internet is None:
        dudas.append("La conexión a internet, que todavía se está comprobando.")

    debil = []
    if ram and ram < RAM_MINIMA_FLUIDA:
        debil.append(f"Tiene {ram:.1f} GB de RAM: el sistema y el navegador dejarían poca memoria libre.")
    if nucleos and nucleos <= 2:
        debil.append(f"Tiene {nucleos} núcleos: el navegador y el servidor compiten por el procesador.")
    if ghz and ghz < 1.6:
        debil.append(f"El procesador trabaja a {ghz} GHz, una velocidad baja para esta interfaz.")
    if gpu == "software" and ram and ram < RAM_HOLGADA:
        debil.append("No tiene aceleración gráfica real: el procesador tendría que dibujar toda la pantalla.")
    if debil:
        return {"modo": "lite", "razones": debil, "dudas": dudas}

    if internet is False:
        return {"modo": "offline", "razones": ["No se detectó conexión a internet: asistente, correo y nube no funcionarían."], "dudas": dudas}

    if not ram or not nucleos:
        return {"modo": "offline", "razones": ["No se pudo medir el equipo por completo: se sugiere el modo que menos exige sin renunciar a la interfaz."], "dudas": dudas}

    if disco == "hdd" and ram < RAM_HOLGADA:
        return {"modo": "offline", "razones": [f"Disco mecánico con {ram:.1f} GB de RAM: MariaDB y varios usuarios a la vez irían lentos."], "dudas": dudas}

    if nucleos >= 4:
        razones = [f"{ram:.1f} GB de RAM y {nucleos} núcleos alcanzan para la base de datos en red y varios usuarios."]
        if gpu != "real":
            razones.append("Funcionará con los efectos visuales apagados, porque no se comprobó una tarjeta gráfica real.")
        return {"modo": "completo", "razones": razones, "dudas": dudas}

    return {"modo": "offline", "razones": [f"Con {nucleos} núcleos conviene un solo usuario en este equipo."], "dudas": dudas}

def _modo_actual():
    config = leer_config()
    if config.get("optimizacion") == "enabled":
        return "lite"
    return "completo" if config.get("modo_db") == "mariadb" or config.get("multiusuarios") == "enabled" else "offline"

def compute_settings(ram_gb, cpu_cores, free_disk_gb, gpu, os_info, modo="completo"):
    ram = ram_gb or 2
    nucleos = cpu_cores or 2
    un_usuario = modo != "completo"

    innodb_buffer_pool_mb = max(int(min(ram * 0.2, 2) * 1024), 256)

    max_cache_disco = int(max(128, free_disk_gb * 0.25 * 1024))
    cache_mb = max(min(int(min(ram * 0.25, 2) * 1024), max_cache_disco), 128)

    if modo == "lite":
        hilos, particiones, cache_mb = 2, 2, min(cache_mb, 256)
    elif un_usuario:
        hilos, particiones = min(max(2, nucleos), 4), min(max(2, nucleos), 4)
    else:
        hilos, particiones = min(max(2, nucleos * 2), 16), min(max(2, nucleos * 2), 16)

    mmap_mb = 128 if ram < 4 else (256 if ram < 8 else 512)
    if sys.maxsize <= 2 ** 32 or modo == "lite":
        mmap_mb = min(128, mmap_mb)

    sqlite_cache_mb = max(8, min(int(ram * 4), 32))
    if modo == "lite":
        sqlite_cache_mb = 8

    efectos = gpu["tipo"] == "real" and not (gpu["vram_mb"] and gpu["vram_mb"] < 128)

    return {
        "INNODB_BUFFER_POOL_SIZE_MB": innodb_buffer_pool_mb,
        "CACHE_SIZE_LIMIT_MB": cache_mb,
        "CACHE_SHARDS": particiones,
        "CACHE_MMAP_SIZE_BYTES": mmap_mb * 1024 * 1024,
        "CACHE_SQLITE_CACHE_PAGES": 8000 if ram < 4 else (16000 if ram < 8 else 32000),
        "WAITRESS_THREADS": hilos,
        "GPU_ENABLED": efectos,
        "VRAM_MB": gpu["vram_mb"],
        "OS_NAME": os_info["name"],
        "OS_VERSION": os_info["version"],
        "SQLITE_CACHE_SIZE_KB": -sqlite_cache_mb * 1024,
        "SQLITE_MMAP_SIZE_BYTES": min(mmap_mb, 256) * 1024 * 1024,
        "SQLITE_TEMP_STORE": 1 if ram < 2 else 2,
        "SQLITE_SYNCHRONOUS": "NORMAL",
        "SQLITE_BUSY_TIMEOUT": 20000,
        "SQLITE_JOURNAL_MODE": "WAL",
    }

def _ruta_analisis():
    return Path(CONFIG_FILE).parent / "system_analysis.env"

def _huella_equipo(modo):
    return f"{modo}|{platform.node()}|{round(get_ram_gb(), 1)}|{get_cpu_cores()}|{platform.machine()}"

def write_env_file(settings, huella=""):
    lineas = [f'{clave}="{valor}"' for clave, valor in settings.items()]
    lineas.append(f'HUELLA_EQUIPO="{huella}"')
    ruta = _ruta_analisis()
    ruta.parent.mkdir(exist_ok=True)
    escribir_atomico(ruta, "\n".join(lineas) + "\n")

def _analisis_vigente(huella):
    try:
        return f'HUELLA_EQUIPO="{huella}"' in _ruta_analisis().read_text(encoding="utf-8")
    except OSError:
        return False

def run(forzar=False):
    modo = _modo_actual()
    huella = _huella_equipo(modo)
    if not forzar and _analisis_vigente(huella):
        return
    ajustes = compute_settings(get_ram_gb(), get_cpu_cores(), get_disk_free_gb(), detectar_gpu(), get_os_info(), modo)
    write_env_file(ajustes, huella)

if __name__ == "__main__":
    run(forzar="--forzar" in sys.argv)

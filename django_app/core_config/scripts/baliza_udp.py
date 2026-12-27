import json
import os
import signal
import socket
import sys
import threading
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
DJANGO_APP_DIR = SCRIPTS_DIR.parent.parent
DATA_DIR = DJANGO_APP_DIR / "core_config" / "data"
CONFIG_FILE = DATA_DIR / "system_config.json"
ESTADO_PANEL = DATA_DIR / "panel.json"
ARCHIVO_PLANTEL = DATA_DIR / "plantel_identidad.json"

PUERTO_BALIZA_DEFECTO = 50505
PUERTO_HTTPS_DEFECTO = int(os.environ.get("ASIC_PUERTO_HTTPS", 8443))
MENSAJE_PING = b"ASIC_DISCOVER_PING"
PREFIJO_RESPUESTA = "ASIC_DISCOVER_PONG"

_intento_carga_inicial = False


def _ip_de_salida():
    for destino in (("10.255.255.255", 1), ("192.168.1.1", 1), ("172.16.0.1", 1)):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(destino)
                ip = s.getsockname()[0]
                if ip and not ip.startswith("127."):
                    return ip
        except OSError:
            continue
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and not ip.startswith("169.254."):
                return ip
    except OSError:
        pass
    return None


def _ip_para_cliente(ip_cliente=None):
    if ip_cliente and ip_cliente not in ("127.0.0.1", "::1", "0.0.0.0"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect((ip_cliente, PUERTO_BALIZA_DEFECTO))
                ip_local = s.getsockname()[0]
                if ip_local and not ip_local.startswith("127."):
                    return ip_local
        except OSError:
            pass
    return _ip_de_salida()


def obtener_url_actual(ip_cliente=None):
    ip_detectada = _ip_para_cliente(ip_cliente)
    if not ip_detectada or ip_detectada.startswith("127."):
        if ESTADO_PANEL.exists():
            try:
                datos = json.loads(ESTADO_PANEL.read_text(encoding="utf-8"))
                if datos.get("ip_fija"):
                    ip_detectada = datos["ip_fija"]
            except (OSError, ValueError):
                pass
    ip_detectada = ip_detectada or "127.0.0.1"
    puerto_https = PUERTO_HTTPS_DEFECTO

    return f"https://{ip_detectada}:{puerto_https}"


def _sincronizar_plantel_desde_bd_una_vez():
    global _intento_carga_inicial
    if _intento_carga_inicial:
        return
    _intento_carga_inicial = True
    try:
        if str(DJANGO_APP_DIR) not in sys.path:
            sys.path.insert(0, str(DJANGO_APP_DIR))
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "asic_core.settings")
        import django
        if not django.apps.apps.ready:
            django.setup()
        from hospital.models import ConfiguracionPlantel
        from hospital.servicios.configuracion import sincronizar_archivo_identidad_plantel
        plantel = ConfiguracionPlantel.objects.first()
        sincronizar_archivo_identidad_plantel(plantel if plantel is not None else False)
    except Exception:
        pass


def obtener_datos_plantel():
    por_defecto = {
        "sistema": "ASIC",
        "nombre_plantel": "Sistema ASIC",
        "rif": "",
        "estado": "",
        "municipio": "",
        "parroquia": "",
        "direccion": "",
    }
    if not ARCHIVO_PLANTEL.exists():
        _sincronizar_plantel_desde_bd_una_vez()

    if ARCHIVO_PLANTEL.exists():
        try:
            datos = json.loads(ARCHIVO_PLANTEL.read_text(encoding="utf-8"))
            if isinstance(datos, dict):
                resultado = dict(por_defecto)
                for k in por_defecto:
                    val = datos.get(k)
                    if isinstance(val, str) and val.strip():
                        resultado[k] = val.strip()
                return resultado
        except (OSError, ValueError):
            pass

    try:
        if CONFIG_FILE.exists():
            datos = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            nombre = (datos.get("nombre_plantel") or "").strip()
            if nombre:
                por_defecto["nombre_plantel"] = nombre
    except (OSError, ValueError):
        pass
    return por_defecto


def obtener_nombre_plantel():
    return obtener_datos_plantel().get("nombre_plantel") or "Sistema ASIC"


class BalizaUDP:
    def __init__(self, puerto=None):
        self.puerto = puerto or int(os.environ.get("ASIC_PUERTO_BALIZA", PUERTO_BALIZA_DEFECTO))
        self.activo = False
        self.sock = None
        self._hilo = None

    def iniciar(self, en_segundo_plano=False):
        self.activo = True
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except OSError:
            pass

        self.sock.bind(("", self.puerto))
        self.sock.settimeout(1.0)
        print(f"[BALIZA UDP] Escuchando solicitudes en puerto UDP {self.puerto}...", flush=True)

        if en_segundo_plano:
            self._hilo = threading.Thread(target=self._bucle_escucha, daemon=True)
            self._hilo.start()
        else:
            self._bucle_escucha()

    def _bucle_escucha(self):
        while self.activo:
            try:
                datos, direccion = self.sock.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                break

            if not datos:
                continue

            if datos.strip().startswith(MENSAJE_PING) or b"ASIC_DISCOVER" in datos:
                ip_cliente = direccion[0] if direccion else None
                url = obtener_url_actual(ip_cliente=ip_cliente)
                datos_plantel = obtener_datos_plantel()
                plantel_limpio = (datos_plantel.get("nombre_plantel") or "Sistema ASIC").replace("|", "-")
                json_identidad = json.dumps(datos_plantel, ensure_ascii=False, separators=(",", ":"))
                respuesta = f"{PREFIJO_RESPUESTA}|{url}|{plantel_limpio}|{json_identidad}".encode("utf-8")
                try:
                    self.sock.sendto(respuesta, direccion)
                    print(f"[BALIZA UDP] Respondido a {direccion[0]}:{direccion[1]} -> {url} ({plantel_limpio})", flush=True)
                except OSError as e:
                    print(f"[BALIZA UDP] Error respondiendo a {direccion}: {e}", flush=True)

    def detener(self):
        self.activo = False
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
        if self._hilo and self._hilo.is_alive():
            self._hilo.join(timeout=1.0)


def main():
    baliza = BalizaUDP()

    def manejar_senal(sig, frame):
        baliza.detener()
        sys.exit(0)

    signal.signal(signal.SIGINT, manejar_senal)
    signal.signal(signal.SIGTERM, manejar_senal)

    try:
        baliza.iniciar()
    except Exception as e:
        print(f"[BALIZA UDP] Error fatal: {e}", file=sys.stderr, flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

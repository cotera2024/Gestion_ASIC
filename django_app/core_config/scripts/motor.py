import getpass
import ipaddress
import json
import os
import subprocess
import sys
import time
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import ip_fija  # noqa: E402
import motor_bd  # noqa: E402
import motor_caddy  # noqa: E402
import motor_red  # noqa: E402
from leer_config import escribir_atomico, leer_config, modo_base_datos  # noqa: E402
from motor_red import INTERFACES_IGNORADAS, IP_HOTSPOT_WINDOWS  # noqa: E402, F401

DJANGO_APP_DIR = SCRIPTS_DIR.parent.parent
BASE_DIR = DJANGO_APP_DIR.parent
DATA_DIR = DJANGO_APP_DIR / "core_config" / "data"
LOG_DIR = DATA_DIR / "logs"
CADDY_DATA_DIR = DATA_DIR / "caddy"
DB_DIR = BASE_DIR / "DataBase" / "mariadb_portable"
ESTADO_PANEL = DATA_DIR / "panel.json"

ES_WINDOWS = sys.platform.startswith("win")
USUARIO = getpass.getuser()
SOCKET_DB = f"/tmp/mysql_asic_{USUARIO}.sock"
PUERTO_DB = 3307
PUERTO_APP = int(os.environ.get("ASIC_PUERTO", 8000))
PUERTO_HTTPS = int(os.environ.get("ASIC_PUERTO_HTTPS", 8443))
PUERTO_BALIZA_UDP = 50505
SIN_VENTANA = subprocess.CREATE_NO_WINDOW if ES_WINDOWS else 0
LOG_MAXIMO = 5 * 1024 * 1024

class ErrorMotor(Exception):
    pass

_puerto_abierto = motor_red.puerto_abierto
_ip_de_salida = motor_red.ip_de_salida

def interfaces_red():
    return motor_red.interfaces_red(obtener_ip_salida=_ip_de_salida)

def direcciones_red():
    return [ip for _, ip, _ in interfaces_red()]

def generar_caddyfile(ips, puerto_https=None, puerto_app=None, datos=None):
    return motor_caddy.generar_caddyfile(
        ips=ips,
        puerto_https=puerto_https or PUERTO_HTTPS,
        puerto_app=puerto_app or PUERTO_APP,
        datos=datos or CADDY_DATA_DIR,
        django_app_dir=DJANGO_APP_DIR,
    )

class Motor:
    def __init__(self):
        self.servidor = None
        self.caddy = None
        self.baliza = None
        self.ips_caddy = []

    @property
    def ruta_caddy(self):
        return motor_caddy.ruta_caddy(BASE_DIR, ES_WINDOWS)

    def modo_con_red(self):
        return leer_config().get("multiusuarios") == "enabled"

    def falta_caddy(self):
        return self.modo_con_red() and not self.ruta_caddy.exists()

    def permite_centralizado(self):
        return self.modo_con_red() and self.ruta_caddy.exists()

    def _estado_guardado(self):
        try:
            return json.loads(ESTADO_PANEL.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _guardar_estado(self, **valores):
        escribir_atomico(ESTADO_PANEL, json.dumps({**self._estado_guardado(), **valores}))

    def preferencia_centralizado(self):
        return bool(self._estado_guardado().get("centralizado")) and self.permite_centralizado()

    def guardar_preferencia(self, centralizado):
        if centralizado:
            self._guardar_estado(centralizado=True, firewall_negado=False)
        else:
            self._guardar_estado(centralizado=False)

    def encendido(self):
        return _puerto_abierto(PUERTO_APP)

    def centralizado_activo(self):
        return self.caddy is not None and self.caddy.poll() is None and _puerto_abierto(PUERTO_HTTPS)

    def url_local(self):
        return f"http://127.0.0.1:{PUERTO_APP}/"

    def ip_fija_activa(self):
        guardada = self._estado_guardado().get("ip_fija")
        return guardada if guardada in direcciones_red() else None

    def url_red(self):
        ips = direcciones_red()
        ip = self.ip_fija_activa() or (ips[0] if ips else None)
        return f"https://{ip}:{PUERTO_HTTPS}/" if ip else ""

    def url_descarga_app(self):
        ips = direcciones_red()
        ip = self.ip_fija_activa() or (ips[0] if ips else None)
        return f"https://{ip}:{PUERTO_HTTPS}/app/" if ip else ""

    def apk_disponible(self):
        apk = DJANGO_APP_DIR / "static" / "descargas" / "SistemaASIC.apk"
        return apk.exists() and apk.is_file() and apk.stat().st_size > 0

    def tamano_apk_mb(self):
        apk = DJANGO_APP_DIR / "static" / "descargas" / "SistemaASIC.apk"
        if apk.exists() and apk.is_file():
            return f"{apk.stat().st_size / (1024 * 1024):.1f} MB"
        return None

    def red_cambio(self):
        actuales = direcciones_red()
        return bool(actuales) and self.centralizado_activo() and sorted(actuales) != sorted(self.ips_caddy)

    def asegurar_ip_fija(self, evitar=None):
        interfaces = [i for i in interfaces_red() if i[2] != "255.255.255.255"]
        estado = self._estado_guardado()
        if not interfaces or estado.get("ip_fija_desactivada") or self.ip_fija_activa():
            return
        interfaz, ip, mascara = interfaces[0]
        presentes = direcciones_red()
        propia = next((c for c in ip_fija.candidatas(ip, mascara) if c in presentes and c != evitar), None)
        if propia:
            self._guardar_estado(ip_fija=propia, ip_fija_interfaz=interfaz, ip_fija_mascara=mascara, ip_fija_modo="junto", ip_fija_no_disponible_en=None)
            return
        red = str(ipaddress.ip_network(f"{ip}/{mascara}", strict=False))
        if estado.get("ip_fija_no_disponible_en") == red:
            return
        descartadas = {evitar} if evitar else set()
        intentos = 1 if ES_WINDOWS else 3
        guardada = estado.get("ip_fija")
        candidata, resultado = None, ip_fija.FALLO
        for numero in range(intentos):
            if numero == 0 and guardada and ipaddress.ip_address(guardada) in ipaddress.ip_network(red) and not ip_fija.direccion_ocupada(guardada):
                candidata = guardada
            else:
                candidata = next((c for c in ip_fija.candidatas(ip, mascara) if c not in descartadas and not ip_fija.direccion_ocupada(c)), None)
            if not candidata:
                break
            resultado = ip_fija.aplicar(interfaz, candidata, mascara, direcciones_red)
            if resultado != ip_fija.FALLO:
                break
            descartadas.add(candidata)
        if resultado == ip_fija.CORRECTO:
            self._guardar_estado(ip_fija=candidata, ip_fija_interfaz=interfaz, ip_fija_mascara=mascara, ip_fija_modo="junto", ip_fija_no_disponible_en=None, ip_fija_motivo=None, ip_fija_aviso_en=None)
            return
        self._guardar_estado(ip_fija_no_disponible_en=red, ip_fija_motivo="sin_libre" if not candidata else resultado)
        if resultado == ip_fija.FALLO and candidata and ES_WINDOWS and estado.get("plan_b_descartado_en") != red:
            self._guardar_estado(plan_b={"ip": candidata, "interfaz": interfaz, "mascara": mascara})

    def _red_actual(self):
        interfaces = [i for i in interfaces_red() if i[2] != "255.255.255.255"]
        return str(ipaddress.ip_network(f"{interfaces[0][1]}/{interfaces[0][2]}", strict=False)) if interfaces else None

    def _permitir_reintento_ip(self):
        if self._estado_guardado().get("ip_fija_motivo") in (ip_fija.FALLO, "sin_libre"):
            self._guardar_estado(ip_fija_no_disponible_en=None)

    def falta_avisar_ip_automatica(self):
        return False

    def al_cambiar_de_red(self):
        self.asegurar_firewall()
        self.reiniciar_caddy()

    def motivo_sin_ip_fija(self):
        if self.ip_fija_activa():
            return ""
        estado = self._estado_guardado()
        if estado.get("ip_fija_desactivada"):
            return "Se eligió usar la IP automática."
        return {
            ip_fija.DENEGADO: "No se dio el permiso de administrador.",
            ip_fija.FALLO: "El sistema operativo no permitió poner la IP fija.",
            "sin_libre": "No hay una dirección libre disponible en esta red.",
        }.get(estado.get("ip_fija_motivo"), "")

    def reintentar_ip_fija(self):
        self._guardar_estado(ip_fija_no_disponible_en=None, ip_fija_desactivada=False, ip_fija_motivo=None, plan_b=None, plan_b_descartado_en=None)
        self.asegurar_ip_fija()
        self._reiniciar_si_centralizado()
        if not self.ip_fija_activa() and not self.plan_b_pendiente():
            raise ErrorMotor(f"No se pudo poner la IP fija. {self.motivo_sin_ip_fija()} El sistema sigue con la IP automática.")

    def asegurar_firewall(self):
        estado = self._estado_guardado()
        if estado.get("firewall_negado"):
            return
        falta_https = ip_fija.firewall_requiere_regla(PUERTO_HTTPS, "TCP")
        falta_baliza = ip_fija.firewall_requiere_regla(PUERTO_BALIZA_UDP, "UDP")
        if not falta_https and not falta_baliza:
            return
        if not ES_WINDOWS and estado.get("firewall_abierto") == PUERTO_HTTPS and estado.get("firewall_udp_abierto") == PUERTO_BALIZA_UDP:
            return
        res_https = ip_fija.abrir_firewall(PUERTO_HTTPS, "TCP") if falta_https else ip_fija.CORRECTO
        res_baliza = ip_fija.abrir_firewall(PUERTO_BALIZA_UDP, "UDP") if falta_baliza else ip_fija.CORRECTO
        if res_https == ip_fija.CORRECTO and res_baliza == ip_fija.CORRECTO:
            self._guardar_estado(firewall_abierto=PUERTO_HTTPS, firewall_udp_abierto=PUERTO_BALIZA_UDP, firewall_negado=False)
        else:
            self._guardar_estado(firewall_negado=True)

    def firewall_pendiente(self):
        return bool(self._estado_guardado().get("firewall_negado")) and self.preferencia_centralizado()

    def caddy_caido(self):
        return self.caddy is not None and self.caddy.poll() is not None and self.encendido() and bool(direcciones_red())

    def router_perdido(self):
        return False

    def plan_b_pendiente(self):
        return None

    def descartar_plan_b(self):
        self._guardar_estado(plan_b=None, plan_b_descartado_en=self._red_actual())

    def usar_plan_b(self):
        plan = self.plan_b_pendiente()
        self._guardar_estado(plan_b=None)
        if not plan:
            return
        puerta = ip_fija.puerta_de_enlace(plan["interfaz"])
        if ip_fija.aplicar_unica(plan["interfaz"], plan["ip"], plan["mascara"], puerta, direcciones_red) != ip_fija.CORRECTO:
            raise ErrorMotor("No se pudo poner la IP fija. El sistema sigue con la IP automática.")
        self._guardar_estado(ip_fija=plan["ip"], ip_fija_interfaz=plan["interfaz"], ip_fija_mascara=plan["mascara"], ip_fija_puerta=puerta, ip_fija_modo="unica", ip_fija_no_disponible_en=None)
        self._reiniciar_si_centralizado()

    def quitar_ip_fija(self):
        self._retirar_ip_fija(desactivar=True)
        self._reiniciar_si_centralizado()

    def _retirar_ip_fija(self, desactivar):
        estado = self._estado_guardado()
        guardada = estado.get("ip_fija")
        if guardada and guardada in direcciones_red():
            resultado = ip_fija.quitar(estado.get("ip_fija_interfaz", ""), guardada, estado.get("ip_fija_mascara", "255.255.255.0"), estado.get("ip_fija_modo", "junto"), direcciones_red)
            if resultado != ip_fija.CORRECTO:
                raise ErrorMotor("No se pudo quitar la IP fija. Se necesita el permiso de administrador.")
        self._guardar_estado(ip_fija=None, ip_fija_interfaz=None, ip_fija_mascara=None, ip_fija_modo=None, ip_fija_puerta=None, ip_fija_motivo=None, ip_fija_no_disponible_en=None, plan_b=None, ip_fija_desactivada=desactivar)

    def cambiar_ip_fija(self):
        anterior = self.ip_fija_activa()
        self._retirar_ip_fija(desactivar=False)
        self.asegurar_ip_fija(evitar=anterior)
        self._reiniciar_si_centralizado()

    def ip_fija_duplicada(self):
        return False

    def huella_certificado(self):
        return motor_caddy.huella_certificado(CADDY_DATA_DIR)

    def _reiniciar_si_centralizado(self):
        if self.centralizado_activo():
            self.cambiar_centralizado(True)

    def iniciar(self, centralizado=False):
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        if modo_base_datos(leer_config()) == "mariadb":
            self._iniciar_mariadb()
        if centralizado:
            self.asegurar_firewall()
        self._iniciar_servidor(centralizado)
        if centralizado:
            self._iniciar_caddy()
            self._iniciar_baliza()

    def cambiar_centralizado(self, centralizado):
        if centralizado:
            self.asegurar_firewall()
        self._detener_proceso("baliza")
        self._detener_proceso("caddy")
        self._detener_proceso("servidor")
        self._iniciar_servidor(centralizado)
        if centralizado:
            self._iniciar_caddy()
            self._iniciar_baliza()

    def reiniciar_caddy(self):
        self._detener_proceso("caddy")
        self._iniciar_caddy()

    def _entorno(self):
        entorno = os.environ.copy()
        analisis = DATA_DIR / "system_analysis.env"
        if analisis.exists():
            for linea in analisis.read_text(encoding="utf-8").splitlines():
                if "=" in linea and not linea.lstrip().startswith("#"):
                    clave, valor = linea.split("=", 1)
                    entorno[clave.strip()] = valor.strip().strip('"')
        entorno["PYTHONUTF8"] = "1"
        return entorno

    def _popen(self, comando, nombre, entorno=None, cwd=None):
        ruta_log = LOG_DIR / f"{nombre}.log"
        if ruta_log.exists() and ruta_log.stat().st_size > LOG_MAXIMO:
            os.replace(ruta_log, f"{ruta_log}.1")
        log = subprocess.DEVNULL if nombre == "servidor" else open(ruta_log, "ab")
        opciones = {"creationflags": SIN_VENTANA} if ES_WINDOWS else {"start_new_session": True}
        return subprocess.Popen(comando, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=entorno, cwd=cwd, **opciones)

    def _ultimas_lineas(self, nombre, cantidad=6):
        try:
            lineas = (LOG_DIR / f"{nombre}.log").read_text(encoding="utf-8", errors="replace").splitlines()
            return "\n".join(lineas[-cantidad:])
        except OSError:
            return ""

    def _admin_db(self, *argumentos):
        return motor_bd.admin_db(DB_DIR, PUERTO_DB, SOCKET_DB, ES_WINDOWS, SIN_VENTANA, *argumentos)

    def _iniciar_mariadb(self):
        return motor_bd.iniciar_mariadb(self, DB_DIR, PUERTO_DB, SOCKET_DB, ES_WINDOWS, SIN_VENTANA, ErrorMotor)

    def _detener_residuo(self, nombre, marca):
        archivo = DATA_DIR / f".{nombre}.pid"
        pids = []
        if archivo.exists():
            try:
                pids.append(int(archivo.read_text().strip()))
            except Exception:
                pass
            archivo.unlink(missing_ok=True)
        try:
            import psutil
            for proc in psutil.process_iter(["pid", "cmdline"]):
                try:
                    cmd = " ".join(proc.info["cmdline"] or [])
                    if marca in cmd and (str(DATA_DIR) in cmd or str(SCRIPTS_DIR) in cmd or str(BASE_DIR) in cmd or nombre in cmd.lower()):
                        pids.append(proc.info["pid"])
                except Exception:
                    pass
            for pid in set(pids):
                try:
                    p = psutil.Process(pid)
                    p.terminate()
                    p.wait(timeout=3)
                except Exception:
                    try:
                        p.kill()
                    except Exception:
                        pass
        except Exception:
            pass

    def _iniciar_servidor(self, centralizado):
        self._detener_residuo("servidor", "servidor.py")
        if _puerto_abierto(PUERTO_APP):
            time.sleep(1)
        if _puerto_abierto(PUERTO_APP):
            try:
                import psutil
                for proc in psutil.process_iter(["pid", "cmdline"]):
                    try:
                        cmd = " ".join(proc.info["cmdline"] or [])
                        if "servidor.py" in cmd:
                            proc.kill()
                    except Exception:
                        pass
                time.sleep(0.5)
            except Exception:
                pass
        if _puerto_abierto(PUERTO_APP):
            raise ErrorMotor(f"El puerto {PUERTO_APP} está en uso por otro programa. Ciérralo e intenta de nuevo.")
        entorno = self._entorno()
        entorno["ASIC_HOST"] = "127.0.0.1"
        entorno["ASIC_PUERTO"] = str(PUERTO_APP)
        entorno["ASIC_LOG_ARCHIVO"] = str(LOG_DIR / "servidor.log")
        entorno.pop("ASIC_CENTRALIZADO", None)
        if centralizado:
            entorno["ASIC_CENTRALIZADO"] = "1"
        self.servidor = self._popen([sys.executable, str(SCRIPTS_DIR / "servidor.py")], "servidor", entorno, cwd=DJANGO_APP_DIR)
        (DATA_DIR / ".servidor.pid").write_text(str(self.servidor.pid))
        for _ in range(120):
            if _puerto_abierto(PUERTO_APP):
                return
            if self.servidor.poll() is not None:
                break
            time.sleep(0.5)
        raise ErrorMotor(f"El servidor no pudo iniciar.\n\n{self._ultimas_lineas('servidor')}")

    def _esperar_red(self, intentos=30):
        for _ in range(intentos):
            ips = direcciones_red()
            if ips:
                return ips
            time.sleep(0.5)
        return []

    def _proteger_datos_caddy(self):
        motor_caddy.proteger_datos_caddy(CADDY_DATA_DIR, ES_WINDOWS, USUARIO, SIN_VENTANA)

    def _iniciar_caddy(self):
        if not self.ruta_caddy.exists():
            raise ErrorMotor("Falta Caddy en runtime/caddy: no se puede activar el modo centralizado.")
        ips = self._esperar_red()
        if not ips:
            raise ErrorMotor("Este equipo no está conectado a ninguna red. Conéctalo al WiFi e intenta de nuevo.")
        self._detener_residuo("caddy", "caddy")
        if _puerto_abierto(PUERTO_HTTPS):
            time.sleep(1)
        if _puerto_abierto(PUERTO_HTTPS):
            try:
                import psutil
                for proc in psutil.process_iter(["pid", "name", "cmdline"]):
                    try:
                        cmd = " ".join(proc.info["cmdline"] or [])
                        if "caddy" in proc.info.get("name", "").lower() or "caddy" in cmd.lower():
                            proc.kill()
                    except Exception:
                        pass
                time.sleep(0.5)
            except Exception:
                pass
        if _puerto_abierto(PUERTO_HTTPS):
            raise ErrorMotor(f"El puerto {PUERTO_HTTPS} está en uso por otro programa.")
        CADDY_DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._proteger_datos_caddy()
        config = CADDY_DATA_DIR / "Caddyfile"
        config.write_text(generar_caddyfile(ips), encoding="utf-8")
        entorno = self._entorno()
        for variable in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "HOME"):
            entorno[variable] = str(CADDY_DATA_DIR)
        if ES_WINDOWS:
            for k in list(entorno.keys()):
                if k.upper() in ("APPDATA", "LOCALAPPDATA"):
                    entorno.pop(k, None)
            entorno["APPDATA"] = str(CADDY_DATA_DIR)
            entorno["LOCALAPPDATA"] = str(CADDY_DATA_DIR)
        else:
            entorno["AppData"] = str(CADDY_DATA_DIR)
        self.caddy = self._popen([str(self.ruta_caddy), "run", "--config", str(config), "--adapter", "caddyfile"], "caddy", entorno, cwd=CADDY_DATA_DIR)
        (DATA_DIR / ".caddy.pid").write_text(str(self.caddy.pid))
        for _ in range(40):
            if _puerto_abierto(PUERTO_HTTPS) or self._escucha_en_red(ips[0]):
                self.ips_caddy = ips
                return
            if self.caddy.poll() is not None:
                break
            time.sleep(0.5)
        raise ErrorMotor(f"No se pudo activar HTTPS.\n\n{self._ultimas_lineas('caddy')}")

    def _iniciar_baliza(self):
        self._detener_residuo("baliza", "baliza_udp.py")
        script = SCRIPTS_DIR / "baliza_udp.py"
        if not script.exists():
            return
        entorno = self._entorno()
        try:
            self.baliza = self._popen([sys.executable, str(script)], "baliza", entorno, cwd=DJANGO_APP_DIR)
            (DATA_DIR / ".baliza.pid").write_text(str(self.baliza.pid))
        except Exception:
            self.baliza = None

    @staticmethod
    def _escucha_en_red(ip):
        return motor_red.puerto_abierto(PUERTO_HTTPS, host=ip)

    def _detener_proceso(self, nombre):
        proceso = getattr(self, nombre)
        if proceso is not None and proceso.poll() is None:
            proceso.terminate()
            try:
                proceso.wait(10)
            except subprocess.TimeoutExpired:
                proceso.kill()
                proceso.wait(5)
        setattr(self, nombre, None)
        (DATA_DIR / f".{nombre}.pid").unlink(missing_ok=True)

    def detener(self):
        self._detener_proceso("baliza")
        self._detener_proceso("caddy")
        self._detener_proceso("servidor")
        self._detener_residuo("servidor", "servidor.py")
        self._detener_residuo("caddy", "caddy")
        self._detener_residuo("baliza", "baliza_udp.py")
        if modo_base_datos(leer_config()) != "mariadb":
            return
        motor_bd.detener_mariadb(DB_DIR, PUERTO_DB, SOCKET_DB, ES_WINDOWS, SIN_VENTANA)

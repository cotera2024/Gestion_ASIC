import ipaddress
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ES_WINDOWS = sys.platform.startswith("win")
SIN_VENTANA = subprocess.CREATE_NO_WINDOW if ES_WINDOWS else 0
ULTIMOS_OCTETOS = range(240, 251)
MAC = re.compile(r"(?!(00[:-]){5}00)([0-9a-f]{2}[:-]){5}[0-9a-f]{2}", re.IGNORECASE)
NOMBRE_SEGURO = re.compile(r"^[\w .()\-]+$")
CANCELADO_POR_LA_PERSONA = 1223

CORRECTO, FALLO, DENEGADO = "correcto", "fallo", "denegado"


def _sistema(*partes):
    return str(Path(os.environ.get("SystemRoot", r"C:\Windows"), "System32", *partes))


def _powershell():
    return _sistema("WindowsPowerShell", "v1.0", "powershell.exe")


def _correr(comando, espera=15):
    return subprocess.run(comando, capture_output=True, text=True, errors="replace", timeout=espera, creationflags=SIN_VENTANA)


def direccion_ocupada(ip):
    try:
        if ES_WINDOWS:
            if "TTL=" in _correr([_sistema("ping.exe"), "-n", "1", "-w", "800", ip]).stdout.upper():
                return True
            vecinos = _correr([_sistema("arp.exe"), "-a", ip])
        else:
            if _correr(["ping", "-c", "1", "-W", "1", ip]).returncode == 0:
                return True
            vecinos = _correr(["ip", "neigh", "show", ip])
    except (OSError, subprocess.TimeoutExpired):
        return True
    return bool(MAC.search(vecinos.stdout))


def direccion_duplicada(ip):
    if not ES_WINDOWS:
        return False
    consulta = f"(Get-NetIPAddress -IPAddress '{ip}' -ErrorAction SilentlyContinue).AddressState"
    try:
        return "duplicate" in _correr([_powershell(), "-NoProfile", "-Command", consulta]).stdout.lower()
    except (OSError, subprocess.TimeoutExpired):
        return False


def candidatas(ip_actual, mascara):
    red = ipaddress.ip_network(f"{ip_actual}/{mascara}", strict=False)
    inicio = ip_actual.rsplit(".", 1)[0]
    for octeto in ULTIMOS_OCTETOS:
        candidata = f"{inicio}.{octeto}"
        direccion = ipaddress.ip_address(candidata)
        if candidata != ip_actual and direccion in red and direccion not in (red.network_address, red.broadcast_address):
            yield candidata


def elegir_libre(ip_actual, mascara, evitar=None):
    return next((c for c in candidatas(ip_actual, mascara) if c != evitar and not direccion_ocupada(c)), None)


def _direccion_linux(ip):
    return f"{ip}/32"


def _nmcli_direcciones(interfaz, cambio):
    conexion = _correr(["nmcli", "-g", "GENERAL.CON-UUID", "device", "show", interfaz]).stdout.strip()
    if not conexion:
        return FALLO
    if _correr(["nmcli", "connection", "modify", conexion] + cambio, 120).returncode != 0:
        return FALLO
    return CORRECTO if _correr(["nmcli", "device", "reapply", interfaz], 30).returncode == 0 else FALLO


def _orden_elevada(*ordenes):
    argumentos = ('/c "' + " && ".join(ordenes) + '"').replace("'", "''")
    return (
        f"try {{ $p = Start-Process -FilePath '{_sistema('cmd.exe')}' -Verb RunAs -Wait -PassThru -WindowStyle Hidden"
        f" -ArgumentList '{argumentos}'; exit $p.ExitCode }} catch {{ exit {CANCELADO_POR_LA_PERSONA} }}"
    )


def _elevar(*ordenes):
    codigo = _correr([_powershell(), "-NoProfile", "-Command", _orden_elevada(*ordenes)], 120).returncode
    if codigo == CANCELADO_POR_LA_PERSONA:
        return DENEGADO
    return CORRECTO if codigo == 0 else FALLO


def _netsh(argumentos):
    return f'"{_sistema("netsh.exe")}" interface ipv4 {argumentos}'


def puerta_de_enlace(interfaz):
    if not ES_WINDOWS:
        salida = _correr(["ip", "-4", "route", "show", "default", "dev", interfaz]).stdout.split()
        return salida[2] if len(salida) > 2 else None
    if not NOMBRE_SEGURO.match(interfaz):
        return None
    consulta = f"(Get-NetRoute -InterfaceAlias '{interfaz}' -DestinationPrefix '0.0.0.0/0' | Select-Object -First 1).NextHop"
    try:
        res = _correr([_powershell(), "-NoProfile", "-Command", consulta]).stdout.strip()
        if res:
            return res
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        salida = _correr([_sistema("route.exe"), "print", "0.0.0.0"]).stdout
        for linea in salida.splitlines():
            partes = linea.split()
            if len(partes) >= 3 and partes[0] == "0.0.0.0" and partes[1] == "0.0.0.0":
                return partes[2]
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def _regla_firewall(puerto, proto="TCP"):
    return f"SistemaASIC-{proto.upper()}-{int(puerto)}"


def _ufw_activo():
    try:
        return "enabled=yes" in Path("/etc/ufw/ufw.conf").read_text().lower().replace(" ", "")
    except OSError:
        return False


def _firewall_windows_activo():
    try:
        estado = _correr([_sistema("netsh.exe"), "advfirewall", "show", "allprofiles", "state"])
        if estado.returncode != 0:
            return False
        texto = estado.stdout.upper()
        return ("ON" in texto) or ("ACTIVADO" in texto)
    except (OSError, subprocess.TimeoutExpired):
        return False


def firewall_requiere_regla(puerto, proto="TCP"):
    if not ES_WINDOWS:
        return _ufw_activo()
    if not _firewall_windows_activo():
        return False
    try:
        return _correr([_sistema("netsh.exe"), "advfirewall", "firewall", "show", "rule", f"name={_regla_firewall(puerto, proto)}"]).returncode != 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def abrir_firewall(puerto, proto="TCP"):
    proto_u = proto.upper()
    if ES_WINDOWS:
        orden = (
            f'"{_sistema("netsh.exe")}" advfirewall firewall add rule name={_regla_firewall(puerto, proto_u)} '
            f"dir=in action=allow protocol={proto_u} localport={int(puerto)} remoteip=localsubnet profile=any"
        )
        resultado = _ejecutar(lambda: _elevar(orden))
        if resultado == CORRECTO and firewall_requiere_regla(puerto, proto_u):
            return FALLO
        return resultado

    def en_linux():
        codigo = _correr(["pkexec", "ufw", "allow", f"{int(puerto)}/{proto.lower()}"], 120).returncode
        if codigo == 126:
            return DENEGADO
        return CORRECTO if codigo == 0 else FALLO
    return _ejecutar(en_linux)


def _confirmar(ip, direcciones_actuales, presente=True):
    for _ in range(20):
        if (ip in direcciones_actuales()) == presente:
            return True
        time.sleep(0.5)
    return False


def _ejecutar(accion):
    try:
        return accion()
    except (OSError, subprocess.TimeoutExpired):
        return FALLO


def aplicar(interfaz, ip, mascara, direcciones_actuales):
    if not NOMBRE_SEGURO.match(interfaz):
        return FALLO
    if ES_WINDOWS:
        accion = lambda: _elevar(
            _netsh(f'set interface "{interfaz}" dhcpstaticipcoexistence=enabled'),
            _netsh(f'add address "{interfaz}" {ip} {mascara}'),
        )
    else:
        accion = lambda: _nmcli_direcciones(interfaz, ["+ipv4.addresses", _direccion_linux(ip)])
    resultado = _ejecutar(accion)
    if resultado != CORRECTO:
        return resultado
    if _confirmar(ip, direcciones_actuales):
        return CORRECTO
    quitar(interfaz, ip, mascara, "junto", direcciones_actuales)
    return FALLO


def aplicar_unica(interfaz, ip, mascara, puerta, direcciones_actuales):
    if not ES_WINDOWS or not NOMBRE_SEGURO.match(interfaz) or not puerta:
        return FALLO
    resultado = _ejecutar(lambda: _elevar(
        _netsh(f'set address name="{interfaz}" source=static address={ip} mask={mascara} gateway={puerta}'),
        _netsh(f'set dnsservers name="{interfaz}" source=static address={puerta} validate=no'),
    ))
    if resultado != CORRECTO:
        return resultado
    if _confirmar(ip, direcciones_actuales) and direccion_ocupada(puerta):
        return CORRECTO
    quitar(interfaz, ip, mascara, "unica", direcciones_actuales)
    return FALLO


def quitar(interfaz, ip, mascara, modo, direcciones_actuales):
    if not NOMBRE_SEGURO.match(interfaz):
        return FALLO
    if not ES_WINDOWS:
        accion = lambda: _nmcli_direcciones(interfaz, ["-ipv4.addresses", _direccion_linux(ip)])
    elif modo == "unica":
        accion = lambda: _elevar(
            _netsh(f'set address name="{interfaz}" source=dhcp'),
            _netsh(f'set dnsservers name="{interfaz}" source=dhcp'),
        )
    else:
        accion = lambda: _elevar(_netsh(f'delete address "{interfaz}" {ip}'))
    resultado = _ejecutar(accion)
    if resultado != CORRECTO:
        return resultado
    return CORRECTO if _confirmar(ip, direcciones_actuales, presente=False) else FALLO

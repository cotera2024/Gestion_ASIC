import ipaddress
import re
import socket

INTERFACES_IGNORADAS = re.compile(
    r"^(lo|tun|tap|wg|ppp|proton|nordlynx|tailscale|zt|docker|veth|br-|virbr|vmnet|vboxnet)"
    r"|loopback|vethernet|virtual|vmware|vpn|hyper-v|tailscale|zerotier|wireguard|openvpn|bluetooth",
    re.IGNORECASE,
)

IP_HOTSPOT_WINDOWS = "192.168.137.1"


def puerto_abierto(puerto, host="127.0.0.1", timeout=0.5):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        return s.connect_ex((host, puerto)) == 0


def ip_de_salida():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return None


def interfaces_red(obtener_ip_salida=None):
    import psutil

    estados = psutil.net_if_stats()
    encontradas = []
    for nombre, direcciones in psutil.net_if_addrs().items():
        if INTERFACES_IGNORADAS.search(nombre) or (nombre in estados and not estados[nombre].isup):
            continue
        for d in direcciones:
            if d.family == socket.AF_INET:
                ip = ipaddress.ip_address(d.address)
                if ip.is_private and not ip.is_loopback and not ip.is_link_local:
                    encontradas.append((nombre, d.address, d.netmask))
    salida = (obtener_ip_salida or ip_de_salida)()
    return sorted(encontradas, key=lambda i: (
        i[1] != salida,
        i[1] == IP_HOTSPOT_WINDOWS,
        not i[1].startswith("192.168."),
        ipaddress.ip_address(i[1]),
    ))


def direcciones_red(obtener_ip_salida=None):
    return [ip for _, ip, _ in interfaces_red(obtener_ip_salida=obtener_ip_salida)]

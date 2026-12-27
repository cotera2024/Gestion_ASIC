import ipaddress
import os
import socket
import time

SEGUNDOS_REFRESCO = 10


def _direcciones_del_equipo():
    hosts = {"localhost", "127.0.0.1", "[::1]"}
    try:
        nombre = socket.gethostname()
        hosts.update({nombre.lower(), f"{nombre.lower()}.local"})
        for info in socket.getaddrinfo(nombre, None):
            hosts.add(_formato_host(info[4][0]))
    except OSError:
        pass
    try:
        import psutil
        for direcciones in psutil.net_if_addrs().values():
            for d in direcciones:
                if d.family in (socket.AF_INET, socket.AF_INET6):
                    hosts.add(_formato_host(d.address))
    except Exception:
        pass
    return hosts


def _formato_host(direccion):
    direccion = direccion.split("%")[0]
    return f"[{direccion}]" if ":" in direccion else direccion


class HostsDelEquipo(list):

    def __init__(self, adicionales=()):
        super().__init__(adicionales)
        self._adicionales = list(adicionales)
        self._refrescado = 0
        self._refrescar()

    def _refrescar(self):
        if time.monotonic() - self._refrescado >= SEGUNDOS_REFRESCO:
            self._refrescado = time.monotonic()
            self[:] = sorted(_direcciones_del_equipo() | set(self._adicionales))

    def __iter__(self):
        self._refrescar()
        return super().__iter__()


def proxies_confiables():
    return {p.strip() for p in os.getenv("PROXIES_CONFIABLES", "").split(",") if p.strip()}


def ip_del_cliente(request, confiables=None):
    remota = request.META.get("REMOTE_ADDR") or "127.0.0.1"
    confiables = proxies_confiables() if confiables is None else confiables
    if remota in confiables:
        for candidata in reversed(request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")):
            candidata = candidata.strip()
            try:
                ipaddress.ip_address(candidata)
            except ValueError:
                continue
            if candidata not in confiables:
                return candidata
    return remota

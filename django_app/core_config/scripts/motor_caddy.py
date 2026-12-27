import hashlib
import os
import ssl
import subprocess
from pathlib import Path


def ruta_caddy(base_dir, es_windows):
    nombre = "caddy.exe" if es_windows else "caddy"
    candidata = base_dir / "runtime" / "caddy" / nombre
    if not candidata.exists():
        carpeta_hermana = "ASIC-Windows" if es_windows else "ASIC-Linux"
        alternativa = base_dir.parent / carpeta_hermana / "runtime" / "caddy" / nombre
        if alternativa.exists():
            return alternativa
    return candidata


# caddy da https local sin dominio en la nube y sirve estaticos y fotos publicas directo pa no ocupar hilos de python
# lo privado de media sigue pasando por django pa validar sesion
def generar_caddyfile(ips, puerto_https, puerto_app, datos, django_app_dir):
    datos = Path(datos)
    sitios = ", ".join(f"https://{ip}:{puerto_https}" for ip in ips)
    certificados = (datos / "almacen" / "pki" / "authorities" / "local").as_posix()
    staticfiles = Path(django_app_dir) / "staticfiles"
    bloque_estaticos = ""
    if staticfiles.is_dir():
        ruta_estaticos = staticfiles.as_posix()
        bloque_estaticos = f"""
	@estaticos_inmutables {{
		path /static/vendor/* /static/assets/* /static/static_templates/*
	}}
	handle @estaticos_inmutables {{
		uri strip_prefix /static
		root * "{ruta_estaticos}"
		header Cache-Control "public, max-age=604800, immutable"
		file_server
	}}
	handle_path /static/* {{
		root * "{ruta_estaticos}"
		header Cache-Control "public, max-age=86400"
		file_server
	}}"""
    media_dir = Path(django_app_dir) / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    ruta_media = media_dir.as_posix()
    bloque_medios_publicos = f"""
	@medios_publicos {{
		path /media/imagenes_noticias/* /media/archivos_noticias/* /media/comentarios_archivos/* /media/respuestas_archivos/* /media/logos/* /media/fondos/*
	}}
	handle @medios_publicos {{
		uri strip_prefix /media
		root * "{ruta_media}"
		header Cache-Control "public, max-age=86400"
		file_server
	}}"""
    return f"""{{
	admin off
	skip_install_trust
	auto_https disable_redirects
	storage file_system "{(datos / 'almacen').as_posix()}"
}}

{sitios} {{
	tls internal
	encode zstd gzip {{
		minimum_length 512
	}}
	handle /asic-certificado.crt {{
		rewrite * /root.crt
		root * "{certificados}"
		file_server
	}}{bloque_estaticos}{bloque_medios_publicos}
	handle {{
		reverse_proxy 127.0.0.1:{puerto_app}
	}}
}}
"""


def proteger_datos_caddy(caddy_data_dir, es_windows, usuario, sin_ventana):
    try:
        if es_windows:
            subprocess.run(
                [
                    str(Path(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "icacls.exe")),
                    str(caddy_data_dir),
                    "/inheritance:r",
                    "/grant:r",
                    f"{usuario}:(OI)(CI)F",
                ],
                capture_output=True,
                creationflags=sin_ventana,
                timeout=30,
            )
        else:
            Path(caddy_data_dir).chmod(0o700)
    except (OSError, subprocess.SubprocessError):
        pass


def huella_certificado(caddy_data_dir):
    raiz = Path(caddy_data_dir) / "almacen" / "pki" / "authorities" / "local" / "root.crt"
    try:
        der = ssl.PEM_cert_to_DER_cert(raiz.read_text(encoding="ascii"))
    except (OSError, ValueError):
        return ""
    return hashlib.sha256(der).hexdigest().upper()

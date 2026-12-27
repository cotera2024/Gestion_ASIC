import base64
import io
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import Group
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse as render
from django.urls import reverse

from hospital.cache.claves import CACHE_PLANTEL_VERSION_KEY
from hospital.cache.etag import construir_etag, respuesta_json_etag
from hospital.cache.versiones import obtener_version_cache
from hospital.carga_diferida import Diferido
from hospital.nucleo.json_rapido import cargar_json_archivo
from hospital.servicios.configuracion import datos_identidad_plantel, plantel_de_pantalla

segno = Diferido("segno")


def obtener_info_apk():
    carpeta_descargas = Path(settings.BASE_DIR) / "static" / "descargas"
    ruta_apk = carpeta_descargas / "SistemaASIC.apk"
    ruta_meta = carpeta_descargas / "apk_version.json"
    disponible = ruta_apk.exists() and ruta_apk.is_file() and ruta_apk.stat().st_size > 0
    tamano_mb = f"{ruta_apk.stat().st_size / (1024 * 1024):.1f} MB" if disponible else ""
    mtime_apk = int(ruta_apk.stat().st_mtime) if disponible else 0
    version_code = 1
    version_name = "1.0.0"
    notas = ""
    mtime_meta = 0
    if ruta_meta.exists() and ruta_meta.is_file():
        try:
            mtime_meta = int(ruta_meta.stat().st_mtime)
            with open(ruta_meta, "r", encoding="utf-8") as f:
                meta = cargar_json_archivo(f)
            if isinstance(meta, dict):
                version_code = int(meta.get("version_code") or 1)
                version_name = str(meta.get("version_name") or "1.0.0").strip()
                notas = str(meta.get("notas") or "").strip()
        except Exception:
            pass
    return {
        "apk_disponible": disponible,
        "apk_version_code": version_code if disponible else 0,
        "apk_version_name": version_name,
        "apk_tamano_mb": tamano_mb,
        "apk_notas": notas,
        "apk_url": "/app/descargar/" if disponible else "",
        "_firma": f"{int(disponible)}-{version_code}-{mtime_apk}-{mtime_meta}",
    }


def _generar_qr_base64(contenido):
    try:
        codigo = segno.make(contenido, error="m", boost_error=False)
        buf = io.BytesIO()
        codigo.save(buf, kind="png", scale=6, border=2, dark="#1a348a", light="white")
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return ""


def adminclick_view(request):
    if request.user.is_authenticated:
        return redirect("afterlogin")
    admin_exists = Group.objects.filter(name="ADMIN", user__isnull=False).exists()
    return render(request, "pc/acceso/bienvenida_administrador.html", {"admin_exists": admin_exists})


def doctorclick_view(request):
    if request.user.is_authenticated:
        return redirect("afterlogin")
    return render(request, "pc/publico/bienvenida_publico.html")


def home_view(request):
    if request.user.is_authenticated:
        return redirect("afterlogin")
    configuracion = plantel_de_pantalla()
    return render(request, "pc/publico/inicio.html", {"configuracion": configuracion})


def aboutus_view(request):
    return render(request, "pc/publico/acerca_de.html")


def manual(request):
    return render(request, "pc/publico/portal_publico.html")


def solicitudes_trabajador(request):
    return render(request, "pc/publico/solicitudes.html")


def portal_descarga_app(request):
    configuracion = plantel_de_pantalla()
    carpeta_descargas = Path(settings.BASE_DIR) / "static" / "descargas"
    ruta_apk = carpeta_descargas / "SistemaASIC.apk"
    ruta_exe = carpeta_descargas / "Conectar_ASIC.exe"
    ruta_exe_32 = carpeta_descargas / "Conectar_ASIC_32.exe"
    ruta_linux = carpeta_descargas / "Conectar_ASIC"
    ruta_deb = carpeta_descargas / "conectar-asic.deb"
    ruta_deb_32 = carpeta_descargas / "conectar-asic-i386.deb"

    tiene_apk = ruta_apk.exists() and ruta_apk.is_file() and ruta_apk.stat().st_size > 0
    tamano_apk = f"{ruta_apk.stat().st_size / (1024 * 1024):.1f} MB" if tiene_apk else None

    tiene_exe = ruta_exe.exists() and ruta_exe.is_file() and ruta_exe.stat().st_size > 0
    tamano_exe = f"{ruta_exe.stat().st_size / 1024:.0f} KB" if tiene_exe else None

    tiene_exe_32 = ruta_exe_32.exists() and ruta_exe_32.is_file() and ruta_exe_32.stat().st_size > 0
    tamano_exe_32 = f"{ruta_exe_32.stat().st_size / 1024:.0f} KB" if tiene_exe_32 else None

    tiene_linux = ruta_linux.exists() and ruta_linux.is_file() and ruta_linux.stat().st_size > 0
    tamano_linux = f"{ruta_linux.stat().st_size / 1024:.0f} KB" if tiene_linux else None

    tiene_deb = ruta_deb.exists() and ruta_deb.is_file() and ruta_deb.stat().st_size > 0
    tamano_deb = f"{ruta_deb.stat().st_size / 1024:.0f} KB" if tiene_deb else None

    tiene_deb_32 = ruta_deb_32.exists() and ruta_deb_32.is_file() and ruta_deb_32.stat().st_size > 0
    tamano_deb_32 = f"{ruta_deb_32.stat().st_size / 1024:.0f} KB" if tiene_deb_32 else None

    ua = request.META.get("HTTP_USER_AGENT", "").lower()
    es_cliente_linux = "linux" in ua and "android" not in ua
    es_cliente_windows = "windows" in ua
    es_cliente_android = "android" in ua

    url_descarga_apk = request.build_absolute_uri(reverse("descargar_apk"))
    url_descarga_exe = request.build_absolute_uri(reverse("descargar_conector_pc"))
    url_portal = request.build_absolute_uri(reverse("descarga_app"))
    qr_descarga_b64 = _generar_qr_base64(url_portal)

    info_apk = obtener_info_apk()
    contexto = {
        "configuracion": configuracion,
        "tiene_apk": tiene_apk,
        "tamano_mb": tamano_apk,
        "tiene_exe": tiene_exe,
        "tamano_exe": tamano_exe,
        "tiene_exe_32": tiene_exe_32,
        "tamano_exe_32": tamano_exe_32,
        "tiene_linux": tiene_linux,
        "tamano_linux": tamano_linux,
        "tiene_deb": tiene_deb,
        "tamano_deb": tamano_deb,
        "tiene_deb_32": tiene_deb_32,
        "tamano_deb_32": tamano_deb_32,
        "es_cliente_linux": es_cliente_linux,
        "es_cliente_windows": es_cliente_windows,
        "es_cliente_android": es_cliente_android,
        "url_descarga": url_descarga_apk,
        "url_descarga_apk": url_descarga_apk,
        "url_descarga_exe": url_descarga_exe,
        "url_portal": url_portal,
        "qr_descarga_b64": qr_descarga_b64,
        "version_app": info_apk["apk_version_name"],
    }
    return render(request, "pc/publico/descarga_app.html", contexto)


def descargar_conector_pc(request):
    formato = request.GET.get("formato", "").lower()
    so = request.GET.get("so", "").lower()
    ua = request.META.get("HTTP_USER_AGENT", "").lower()
    es_linux = so == "linux" or ("linux" in ua and "android" not in ua and so != "windows")

    carpeta_descargas = Path(settings.BASE_DIR) / "static" / "descargas"
    if formato in ("deb_i386", "i386", "deb32"):
        ruta = carpeta_descargas / "conectar-asic-i386.deb"
        nombre = "conectar-asic-i386.deb"
        mime = "application/vnd.debian.binary-package"
    elif formato == "deb" or (es_linux and formato != "binario"):
        ruta = carpeta_descargas / "conectar-asic.deb"
        nombre = "conectar-asic.deb"
        mime = "application/vnd.debian.binary-package"
    elif formato in ("exe_32", "exe32", "win32", "32"):
        ruta = carpeta_descargas / "Conectar_ASIC_32.exe"
        nombre = "Conectar_ASIC_32.exe"
        mime = "application/vnd.microsoft.portable-executable"
    elif formato in ("binario_32", "binario32", "linux32"):
        ruta = carpeta_descargas / "Conectar_ASIC_32"
        nombre = "Conectar_ASIC_32"
        mime = "application/x-executable"
    elif formato == "binario" or (es_linux and formato == "binario"):
        ruta = carpeta_descargas / "Conectar_ASIC"
        nombre = "Conectar_ASIC"
        mime = "application/x-executable"
    else:
        ruta = carpeta_descargas / "Conectar_ASIC.exe"
        nombre = "Conectar_ASIC.exe"
        mime = "application/vnd.microsoft.portable-executable"

    if not ruta.exists() or not ruta.is_file():
        raise Http404(f"El archivo conector ({nombre}) aún no está disponible para descarga.")

    return FileResponse(
        open(ruta, "rb"),
        as_attachment=True,
        filename=nombre,
        content_type=mime,
    )


def descargar_apk_binario(request):
    carpeta_descargas = Path(settings.BASE_DIR) / "static" / "descargas"
    ruta_apk = carpeta_descargas / "SistemaASIC.apk"
    if not ruta_apk.exists() or not ruta_apk.is_file():
        raise Http404("El archivo de la aplicación móvil (SistemaASIC.apk) aún no está disponible para descarga.")

    return FileResponse(
        open(ruta_apk, "rb"),
        as_attachment=True,
        filename="SistemaASIC.apk",
        content_type="application/vnd.android.package-archive",
    )


def identidad_plantel_app(request):
    v_plantel = obtener_version_cache(CACHE_PLANTEL_VERSION_KEY)
    info_apk = obtener_info_apk()
    etag = construir_etag("plantel-id", f"v{v_plantel}-{info_apk['_firma']}")

    def _construir():
        datos = datos_identidad_plantel()
        datos.update({k: v for k, v in info_apk.items() if not k.startswith("_")})
        return datos

    return respuesta_json_etag(request, etag, _construir, publico=True)

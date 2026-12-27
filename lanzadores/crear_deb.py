#!/usr/bin/env python3
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parent
BINARIO_AMD64 = AQUI / "Conectar ASIC"
BINARIO_I386 = AQUI / "Conectar ASIC 32"
ICONO_PNG = REPO / "django_app" / "static" / "assets" / "favicon" / "android-chrome-192x192.png"
STATIC_DESCARGAS = REPO / "django_app" / "static" / "descargas"

VERSION = "1.0.0"


def empaquetar(binario_fuente: Path, arch: str, nombre_salida: str):
    if not binario_fuente.exists():
        print(f"[AVISO] Omitiendo paquete {arch} (no existe {binario_fuente})")
        return

    with tempfile.TemporaryDirectory(prefix=f"asic_deb_{arch}_") as tmpdir:
        raiz = Path(tmpdir)
        debian_dir = raiz / "DEBIAN"
        bin_dir = raiz / "usr" / "bin"
        apps_dir = raiz / "usr" / "share" / "applications"
        pixmaps_dir = raiz / "usr" / "share" / "pixmaps"

        debian_dir.mkdir(parents=True)
        bin_dir.mkdir(parents=True)
        apps_dir.mkdir(parents=True)
        pixmaps_dir.mkdir(parents=True)

        destino_bin = bin_dir / "conectar-asic"
        shutil.copy2(binario_fuente, destino_bin)
        destino_bin.chmod(0o755)

        destino_icono = pixmaps_dir / "sistema-asic.png"
        shutil.copy2(ICONO_PNG, destino_icono)
        destino_icono.chmod(0o644)

        desktop_content = (
            "[Desktop Entry]\n"
            "Name=Conectar con Sistema ASIC\n"
            "Comment=Acceso y autodescubrimiento al Sistema ASIC en la red local\n"
            "Exec=/usr/bin/conectar-asic\n"
            "Icon=sistema-asic\n"
            "Terminal=false\n"
            "Type=Application\n"
            "Categories=Network;Office;Science;MedicalSoftware;\n"
            "Keywords=asic;hospital;medico;salud;cdi;red;\n"
            "StartupNotify=true\n"
        )
        destino_desktop = apps_dir / "conectar-asic.desktop"
        destino_desktop.write_text(desktop_content, encoding="utf-8")
        destino_desktop.chmod(0o644)

        tamano_kb = (binario_fuente.stat().st_size + ICONO_PNG.stat().st_size + 4096) // 1024
        control_content = (
            "Package: conectar-asic\n"
            f"Version: {VERSION}\n"
            "Section: net\n"
            "Priority: optional\n"
            f"Architecture: {arch}\n"
            "Depends: xdg-utils\n"
            "Recommends: zenity | kdialog | libnotify-bin\n"
            f"Installed-Size: {tamano_kb}\n"
            "Maintainer: Sistema ASIC <desarrollo@asic.gob.ve>\n"
            "Description: Conector y autodescubrimiento del Sistema ASIC\n"
            " Herramienta de enlace para estaciones de trabajo Linux (Mint, Canaima, Ubuntu, Debian).\n"
            " Detecta automaticamente el servidor hospitalario ASIC en el Wi-Fi o red local\n"
            " mediante baliza UDP y abre el navegador seguro predeterminado sin configurar IPs manuales.\n"
        )
        (debian_dir / "control").write_text(control_content, encoding="utf-8")

        postinst_script = (
            "#!/bin/sh\nset -e\n"
            "if [ -x /usr/bin/update-desktop-database ]; then update-desktop-database -q || true; fi\n"
            "if [ -x /usr/bin/gtk-update-icon-cache ]; then gtk-update-icon-cache -q -t /usr/share/pixmaps || true; fi\n"
            "exit 0\n"
        )
        postinst = debian_dir / "postinst"
        postinst.write_text(postinst_script, encoding="utf-8")
        postinst.chmod(0o755)

        postrm = debian_dir / "postrm"
        postrm.write_text(postinst_script, encoding="utf-8")
        postrm.chmod(0o755)

        raiz.chmod(0o755)
        for elemento in raiz.rglob("*"):
            if elemento.is_dir():
                elemento.chmod(0o755)

        deb_temporal = raiz.parent / nombre_salida
        subprocess.run(
            ["dpkg-deb", "--build", "--root-owner-group", str(raiz), str(deb_temporal)],
            check=True,
            capture_output=True,
            text=True,
        )

        STATIC_DESCARGAS.mkdir(parents=True, exist_ok=True)
        shutil.copy2(deb_temporal, STATIC_DESCARGAS / nombre_salida)
        shutil.copy2(deb_temporal, AQUI / nombre_salida)

        salida = STATIC_DESCARGAS / nombre_salida
        print(f"Paquete .deb ({arch}) creado exitosamente: {salida} ({salida.stat().st_size / 1024:.1f} KB)")


def crear_todos_los_deb():
    if not ICONO_PNG.exists():
        raise FileNotFoundError(f"No existe el icono {ICONO_PNG}.")

    empaquetar(BINARIO_AMD64, "amd64", "conectar-asic.deb")

    if BINARIO_I386.exists():
        empaquetar(BINARIO_I386, "i386", "conectar-asic-i386.deb")


if __name__ == "__main__":
    crear_todos_los_deb()

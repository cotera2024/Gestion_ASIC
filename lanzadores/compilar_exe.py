#!/usr/bin/env python3
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

AQUI = Path(__file__).resolve().parent
STATIC_DESCARGAS = AQUI.parent / "django_app" / "static" / "descargas"
STATIC_DESCARGAS.mkdir(parents=True, exist_ok=True)

ICONO = AQUI.parent / "django_app/static/assets/favicon/android-chrome-512x512.png"
if ICONO.exists():
    Image.open(ICONO).convert("RGBA").save(AQUI / "asic.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

subprocess.run(
    [sys.executable, "-m", "ziglang", "cc", "-target", "x86_64-windows-gnu", "-Os", "-s", "-Wl,--subsystem,windows",
     "lanzador.c", "lanzador.rc", "-luser32", "-o", "Sistema ASIC.exe"],
    cwd=AQUI, check=True,
)

subprocess.run(
    [sys.executable, "-m", "ziglang", "cc", "-target", "x86_64-linux-musl", "-Os", "-s", "-static", "-fno-PIE", "-no-pie",
     "lanzador_linux.c", "-o", "Sistema ASIC"],
    cwd=AQUI, check=True,
)

subprocess.run(
    [sys.executable, "-m", "ziglang", "cc", "-target", "x86_64-windows-gnu", "-Os", "-s", "-Wl,--subsystem,windows",
     "conectar_asic.c", "conectar_asic.rc", "-lws2_32", "-lshell32", "-luser32", "-o", "Conectar ASIC.exe"],
    cwd=AQUI, check=True,
)

subprocess.run(
    [sys.executable, "-m", "ziglang", "cc", "-target", "x86-windows-gnu", "-Os", "-s", "-Wl,--subsystem,windows",
     "conectar_asic.c", "conectar_asic.rc", "-lws2_32", "-lshell32", "-luser32", "-o", "Conectar ASIC 32.exe"],
    cwd=AQUI, check=True,
)

subprocess.run(
    [sys.executable, "-m", "ziglang", "cc", "-target", "x86_64-linux-musl", "-Os", "-s", "-static", "-fno-PIE", "-no-pie",
     "conectar_asic_linux.c", "-o", "Conectar ASIC"],
    cwd=AQUI, check=True,
)

subprocess.run(
    [sys.executable, "-m", "ziglang", "cc", "-target", "x86-linux-musl", "-Os", "-s", "-static", "-fno-PIE", "-no-pie",
     "conectar_asic_linux.c", "-o", "Conectar ASIC 32"],
    cwd=AQUI, check=True,
)

shutil.copy2(AQUI / "Conectar ASIC.exe", STATIC_DESCARGAS / "Conectar_ASIC.exe")
if (AQUI / "Conectar ASIC 32.exe").exists():
    shutil.copy2(AQUI / "Conectar ASIC 32.exe", STATIC_DESCARGAS / "Conectar_ASIC_32.exe")
shutil.copy2(AQUI / "Conectar ASIC", STATIC_DESCARGAS / "Conectar_ASIC")
if (AQUI / "Conectar ASIC 32").exists():
    shutil.copy2(AQUI / "Conectar ASIC 32", STATIC_DESCARGAS / "Conectar_ASIC_32")

APK_RELEASE = AQUI.parent / "cliente_movil" / "app" / "build" / "outputs" / "apk" / "release" / "app-release.apk"
if APK_RELEASE.exists():
    shutil.copy2(APK_RELEASE, STATIC_DESCARGAS / "SistemaASIC.apk")

for sobrante in AQUI.glob("*.pdb"):
    sobrante.unlink()

subprocess.run([sys.executable, str(AQUI / "crear_deb.py")], cwd=AQUI, check=True)

print("¡Compilación de lanzadores completada con éxito!")

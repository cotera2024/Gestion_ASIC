#!/usr/bin/env python3

import os
import sys
import json
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
DJANGO_APP_DIR = CURRENT_DIR.parent.parent
PROJECT_ROOT = DJANGO_APP_DIR.parent

sys.path.insert(0, str(DJANGO_APP_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "asic_core.settings")

def print_header(title):
    print("\n" + "=" * 60)
    print(f" {title}")
    print("=" * 60)

def main():
    print_header("ASIC SYSTEM HEALTHCHECK & DIAGNOSTIC")
    errores = []
    advertencias = []

    config_file = DJANGO_APP_DIR / "core_config" / "data" / "system_config.json"
    print(f"[*] Leyendo configuración: {config_file}")
    if config_file.exists():
        try:
            with open(config_file, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            modo = "sqlite" if (cfg.get("optimizacion") == "enabled" and cfg.get("multiusuarios") == "disabled") else "mariadb"
            print(f"  [OK] Modo detectado: {modo.upper()}")
            print(f"  [OK] Optimización: {cfg.get('optimizacion')} | Multi-usuario: {cfg.get('multiusuarios')} | Online: {cfg.get('online')}")
        except Exception as e:
            errores.append(f"Error leyendo {config_file}: {e}")
    else:
        advertencias.append(f"Archivo {config_file} no encontrado. Se usarán defaults.")

    print("\n[*] Inicializando Django...")
    try:
        import django
        django.setup()
        print("  [OK] Django core cargado correctamente.")
    except Exception as e:
        print(f"  [ERROR] Error crítico al inicializar Django: {e}")
        return 1

    from django.conf import settings

    print("\n[*] Verificando claves maestras de seguridad...")
    sec_key = getattr(settings, "SECRET_KEY", None)
    if sec_key and len(sec_key) > 20:
        print("  [OK] SECRET_KEY configurada adecuadamente.")
    else:
        errores.append("SECRET_KEY no válida o demasiado corta.")

    crypto_key = getattr(settings, "CRYPTO_KEY", None)
    if crypto_key:
        print(f"  [OK] CRYPTO_KEY presente: {crypto_key[:10]}...")
    else:
        errores.append("CRYPTO_KEY no configurada en el entorno.")

    print("\n[*] Comprobando conexión a la Base de Datos...")
    try:
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1;")
            row = cursor.fetchone()
            if row and row[0] == 1:
                db_engine = connection.settings_dict.get('ENGINE', '')
                print(f"  [OK] Conexión exitosa a BD ({db_engine.split('.')[-1]})")
    except Exception as e:
        errores.append(f"Fallo en conexión a Base de Datos: {e}")

    print("\n[*] Probando subsistema DiskCache...")
    try:
        from django.core.cache import cache
        test_key = "__system_healthcheck_test__"
        cache.set(test_key, "OK", timeout=10)
        cached_val = cache.get(test_key)
        if cached_val == "OK":
            cache.delete(test_key)
            print("  [OK] DiskCache operativo (Lectura/Escritura OK en shards de disco).")
        else:
            errores.append("DiskCache falló al recuperar valor de prueba.")
    except Exception as e:
        errores.append(f"Excepción en DiskCache: {e}")

    print("\n[*] Consultando modelos principales...")
    try:
        from hospital.models import Trabajador, Expediente, Noticia, PlanillaDinamica
        total_trab = Trabajador.objects.count()
        total_exp = Expediente.objects.count()
        total_not = Noticia.objects.count()
        total_plan = PlanillaDinamica.objects.count()
        print(f"  [OK] Trabajadores registrados: {total_trab}")
        print(f"  [OK] Expedientes activos:      {total_exp}")
        print(f"  [OK] Noticias en portal:       {total_not}")
        print(f"  [OK] Planillas dinámicas:      {total_plan}")
    except Exception as e:
        errores.append(f"Error consultando modelos: {e}")

    print_header("RESUMEN DE DIAGNÓSTICO")
    if advertencias:
        print(f"Advertencias ({len(advertencias)}):")
        for adv in advertencias:
            print(f"   - {adv}")

    if errores:
        print(f"Errores Críticos ({len(errores)}):")
        for err in errores:
            print(f"   - {err}")
        print("\nEstado del sistema: NO APTO PARA OPERACIONES SEGURAS. Corrija los errores.")
        return 1
    else:
        print("SISTEMA OPERATIVO: todas las verificaciones completadas sin errores.")
        return 0

if __name__ == "__main__":
    sys.exit(main())

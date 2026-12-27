import os

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.template.response import TemplateResponse as render
import psutil


def supremo(request):
    return render(request, "pc/ajustes/menu_ajustes.html")


process = psutil.Process(os.getpid())
_CPU_CORES = max(1, os.cpu_count() or 1)
process.cpu_percent(interval=None)


def _formatear_tamano_archivo(bytes_cant):
    if bytes_cant >= 1024 * 1024 * 1024:
        return f"{bytes_cant / (1024 * 1024 * 1024):.2f} GB"
    elif bytes_cant >= 1024 * 1024:
        return f"{bytes_cant / (1024 * 1024):.1f} MB"
    elif bytes_cant >= 1024:
        return f"{bytes_cant / 1024:.0f} KB"
    return f"{bytes_cant} B"


def obtener_metricas_almacenamiento_asic():
    cached = cache.get("asic_storage_metrics_v2")
    if cached:
        return cached

    def _dir_size(path):
        tot = 0
        if not path or not os.path.exists(path):
            return 0
        try:
            for entry in os.scandir(path):
                try:
                    if entry.is_file(follow_symlinks=False):
                        tot += entry.stat().st_size
                    elif entry.is_dir(follow_symlinks=False):
                        tot += _dir_size(entry.path)
                except (OSError, PermissionError):
                    continue
        except (OSError, PermissionError):
            pass
        return tot

    media_dir = str(settings.MEDIA_ROOT)
    media_bytes = _dir_size(media_dir)

    db_dir = os.path.abspath(os.path.join(settings.BASE_DIR, "..", "DataBase"))
    backups_dir = os.path.join(db_dir, "backups_automaticos")
    backups_bytes = _dir_size(backups_dir)

    db_total = _dir_size(db_dir)
    db_bytes = max(0, db_total - backups_bytes)

    total_asic_bytes = media_bytes + backups_bytes + db_bytes

    try:
        disk_usage = psutil.disk_usage(os.getcwd())
        free_bytes = disk_usage.free
        denom = total_asic_bytes + free_bytes
        disk_percent = round((total_asic_bytes / denom) * 100, 1) if denom > 0 else 0
    except Exception:
        disk_percent = 0

    media_str = _formatear_tamano_archivo(media_bytes)
    backups_str = _formatear_tamano_archivo(backups_bytes)
    db_str = _formatear_tamano_archivo(db_bytes)
    total_str = _formatear_tamano_archivo(total_asic_bytes)

    disk_text = f"Almacenamiento ASIC: {total_str} (Media: {media_str} | Backups: {backups_str} | BD: {db_str})"

    res = {
        "disk_percent": disk_percent,
        "disk_total_str": total_str,
        "disk_media_str": media_str,
        "disk_backups_str": backups_str,
        "disk_db_str": db_str,
        "disk_text": disk_text,
        "disk_mb": round(total_asic_bytes / (1024 * 1024), 1),
    }

    cache.set("asic_storage_metrics_v2", res, timeout=60)
    return res


def system_stats(request):
    cached_stats = cache.get("asic_system_stats_live")
    if cached_stats:
        return JsonResponse(cached_stats)

    ram_dedicada_bytes = process.memory_info().rss
    ram_dedicada_mb = ram_dedicada_bytes / (1024 * 1024)
    ram_porcentaje_dedicado = process.memory_percent()
    cpu_dedicado = min(100.0, process.cpu_percent(interval=None) / _CPU_CORES)

    storage = obtener_metricas_almacenamiento_asic()

    data = {
        "cpu": round(cpu_dedicado, 1),
        "ram": round(ram_porcentaje_dedicado, 1),
        "ram_mb": round(ram_dedicada_mb, 1),
        "disk": storage["disk_percent"],
        "disk_mb": storage["disk_mb"],
        "disk_total": storage["disk_total_str"],
        "disk_text": storage["disk_text"],
        "disk_media": storage["disk_media_str"],
        "disk_backups": storage["disk_backups_str"],
        "disk_db": storage["disk_db_str"],
    }
    cache.set("asic_system_stats_live", data, timeout=2)
    return JsonResponse(data)

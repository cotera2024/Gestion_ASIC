from django.core.cache import cache
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Vacía la caché y compacta sus archivos para eliminar datos guardados antes de cifrarla. Ejecutar con el servidor detenido."

    def handle(self, *args, **options):
        cache.clear()
        interna = getattr(cache, "_cache", None)
        for shard in getattr(interna, "_shards", []):
            shard._sql("VACUUM")
            shard._sql("PRAGMA wal_checkpoint(TRUNCATE)")
        self.stdout.write(self.style.SUCCESS("Caché vaciada. Se regenerará cifrada con el uso."))

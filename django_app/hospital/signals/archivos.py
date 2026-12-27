import logging

from django.core.files.storage import default_storage
from django.db.models.signals import post_delete, post_save, pre_save

from hospital.models import (
    PreferenciasUsuario,
    ArchivoAdicional, ArchivoNoticia, CarnetPatria, Comentario, ConfiguracionPlantel, Documento, DocumentoIdentidad,
    ImagenNoticia, Respuesta, SaludPerfil,
)
from hospital.signals.base import _al_confirmar

logger = logging.getLogger(__name__)

CAMPOS_DE_ARCHIVO = {
    ArchivoAdicional: ("archivo",),
    DocumentoIdentidad: ("archivo_anverso", "archivo_reverso"),
    CarnetPatria: ("imagen_anverso", "imagen_reverso"),
    SaludPerfil: ("vacuna_tarjeta_anverso", "vacuna_tarjeta_reverso"),
    ImagenNoticia: ("imagen",),
    ArchivoNoticia: ("archivo",),
    Comentario: ("archivo",),
    Respuesta: ("archivo",),
    Documento: ("archivo_adjunto",),
    ConfiguracionPlantel: ("logo_izq", "logo_centro", "logo_der", "sello", "foto_plantel"),
    PreferenciasUsuario: ("fondo", "fondo_movil"),
}


def _borrar_del_disco(nombres):
    def _borrar():
        for nombre in nombres:
            try:
                if default_storage.exists(nombre):
                    default_storage.delete(nombre)
            except Exception as e:
                logger.error(f"No se pudo eliminar el archivo '{nombre}': {e}")
    if nombres:
        _al_confirmar(_borrar)


def _conectar_limpieza_de_archivos(modelo, campos):
    def recordar_archivos(sender, instance, **kwargs):
        previos = sender.objects.filter(pk=instance.pk).values(*campos).first() if instance.pk else None
        instance._archivos_previos = previos or {}

    def borrar_reemplazados(sender, instance, **kwargs):
        previos = instance.__dict__.pop("_archivos_previos", {})
        _borrar_del_disco([
            nombre for campo, nombre in previos.items()
            if nombre and nombre != getattr(getattr(instance, campo), "name", None)
        ])

    def borrar_al_eliminar(sender, instance, **kwargs):
        _borrar_del_disco([getattr(instance, campo).name for campo in campos if getattr(instance, campo)])

    pre_save.connect(recordar_archivos, sender=modelo, weak=False)
    post_save.connect(borrar_reemplazados, sender=modelo, weak=False)
    post_delete.connect(borrar_al_eliminar, sender=modelo, weak=False)


for _modelo, _campos in CAMPOS_DE_ARCHIVO.items():
    _conectar_limpieza_de_archivos(_modelo, _campos)

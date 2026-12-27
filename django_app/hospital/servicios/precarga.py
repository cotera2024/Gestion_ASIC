from hospital.servicios.noticias.comentarios import precargar_cache_comentarios
from hospital.servicios.noticias.portal import precargar_cache_noticias
from hospital.servicios.personal.buscador import obtener_data_buscador_universal
from hospital.servicios.personal.listados import precargar_cache_trabajadores
from hospital.servicios.planillas.cache import precargar_cache_planillas
from hospital.servicios.reportes.grafica import obtener_data_grafica
from hospital.servicios.reportes.masivo import obtener_data_reporte_masivo


def precargar_reportes_background():
    precargar_cache_trabajadores()
    precargar_cache_planillas()
    obtener_data_buscador_universal(True)
    obtener_data_reporte_masivo(True)
    obtener_data_grafica(True)
    precargar_cache_noticias()
    precargar_cache_comentarios()

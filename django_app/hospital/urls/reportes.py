from django.urls import path

from hospital.decorators import group_protection
from hospital.views.reportes import estadisticas, mapa

urlpatterns = [
    path('reporte/', group_protection(estadisticas.reportegrafica), name='dashboard_reportes'),
    path('api/reporte-scroll/', group_protection(estadisticas.api_reporte_scroll), name='api_reporte_scroll'),
    path('api/nominatim-proxy/', group_protection(mapa.nominatim_proxy), name='nominatim_proxy'),
]

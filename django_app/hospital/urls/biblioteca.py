from django.urls import path

from hospital.decorators import admin_protection, group_protection
from hospital.views.biblioteca import carpetas, documentos, herramientas

urlpatterns = [
    path('tinymce/upload/', admin_protection(documentos.upload_image), name='upload_image'),
    path('documento/nuevo/', admin_protection(documentos.crear_documento), name='crear_documento'),
    path('documento/importar/', admin_protection(documentos.importar_documento), name='importar_documento'),
    path('documento/editar/<int:pk>/', admin_protection(documentos.editar_documento), name='editar_documento'),
    path('documento/eliminar/<int:pk>/', admin_protection(documentos.eliminar_documento), name='eliminar_documento'),
    path('carpeta/nueva/', admin_protection(carpetas.api_crear_carpeta), name='crear_carpeta'),
    path('api/crear_carpeta/', admin_protection(carpetas.api_crear_carpeta), name='api_crear_carpeta'),
    path('api/editar_carpeta/', admin_protection(carpetas.api_editar_carpeta), name='api_editar_carpeta'),
    path('api/biblioteca/estado/', group_protection(carpetas.api_estado_biblioteca), name='api_estado_biblioteca'),
    path('api/mover/', admin_protection(carpetas.api_mover_documento), name='api_mover_documento'),
    path('api/documento/<int:pk>/contenido/', group_protection(documentos.api_obtener_contenido), name='api_obtener_contenido'),
    path('api/documento/<int:id_documento>/pdf-stream/', group_protection(documentos.generar_pdf_stream), name='pdf_stream_movil'),
    path('api/documento/<int:id_documento>/word/', group_protection(documentos.descargar_documento_word), name='descargar_documento_word'),
    path('biblioteca/', group_protection(documentos.biblioteca_digital), name='biblioteca'),
    path('htmx/num-letras/', group_protection(herramientas.herramienta_num_letras), name='htmx_num_letras'),
    path('herramientas/convertir/', group_protection(herramientas.herramienta_num_letras), name='convertir_herramientas'),
]

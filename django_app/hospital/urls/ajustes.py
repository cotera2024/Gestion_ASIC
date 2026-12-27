from django.urls import path

from hospital.decorators import admin_protection, group_protection
from hospital.views.ajustes import catalogos, menu, personalizacion, plantel, servicios_externos, supervisores

urlpatterns = [
    path('ajustes/', admin_protection(menu.supremo), name='supremo'),
    path('supremo/', admin_protection(menu.supremo)),
    path('personalizacion/', group_protection(personalizacion.personalizacion), name='personalizacion'),
    path('personalizacion/guardar/', group_protection(personalizacion.guardar_preferencias), name='guardar_preferencias'),
    path('personalizacion/restablecer/', group_protection(personalizacion.restablecer_preferencias), name='restablecer_preferencias'),
    path('personalizacion/fondo/<str:dispositivo>/', group_protection(personalizacion.cambiar_fondo), name='cambiar_fondo'),
    path('personalizacion/portada/', admin_protection(personalizacion.cambiar_portada), name='cambiar_portada'),
    path("system-stats/", admin_protection(menu.system_stats), name="system_stats"),
    path("configurar-plantel/", admin_protection(plantel.configuracion_plantel), name="configuracion_plantel"),
    path("asignar-sueldo-masivo/", admin_protection(plantel.asignar_sueldo_masivo), name="asignar_sueldo_masivo"),
    path('admin-sistema/', admin_protection(catalogos.admin_sistema), name='admin_sistema'),
    path('supervisores/', admin_protection(supervisores.listar_supervisores), name='listar_supervisores'),
    path('crear_supervisor/', admin_protection(supervisores.crear_supervisor), name='crear_supervisor'),
    path('panel_supervisores/', admin_protection(supervisores.panel_supervisores), name='panel_supervisores'),
    path('panel_supervisores/estado/<int:user_id>/', admin_protection(supervisores.toggle_supervisor), name='toggle_supervisor'),
    path('panel_supervisores/clave/<int:user_id>/', admin_protection(supervisores.restablecer_clave_supervisor), name='restablecer_clave_supervisor'),
    path('panel_supervisores/eliminar/<int:user_id>/', admin_protection(supervisores.eliminar_supervisor), name='eliminar_supervisor'),
    path('api/arbol-grado/<int:grado_id>/', admin_protection(catalogos.api_arbol_grado), name='api_arbol_grado'),
    path('api/arbol-completo/', admin_protection(catalogos.api_arbol_completo), name='api_arbol_completo'),
    path('api/cargos_por_grado/<int:grado_id>/', admin_protection(catalogos.api_cargos_por_grado), name='api_cargos_por_grado'),
    path('api/funciones_por_cargo/<int:cargo_id>/', admin_protection(catalogos.api_funciones_por_cargo), name='api_funciones_por_cargo'),
    path("ajustes/servicios/", admin_protection(servicios_externos.edit_client_settings), name="edit_client_settings"),
    path("settings/", admin_protection(servicios_externos.edit_client_settings)),
    path('verificar/<str:accion>/', group_protection(servicios_externos.verificar_configuracion), name='verificar_configuracion'),
    path('verificar-plantel/', group_protection(plantel.verificar_plantel), name='verificar_plantel'),
]

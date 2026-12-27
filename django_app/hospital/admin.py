from django.shortcuts import redirect
from django.contrib import admin
from .models import Trabajador, GradoInstruccion, Cargo, Funciones


@admin.register(Trabajador)
class TrabajadorAdmin(admin.ModelAdmin):
    list_display = ("nombres", "apellidos", "cedula", "mostrar_cargos", "estatus", "dependencia")
    search_fields = ("nombres", "apellidos", "cedula", "codigo", "correo")
    list_filter = ("sexo", "estatus", "dependencia", "grado_instruccion")

    def mostrar_cargos(self, obj):
        return ", ".join(c.nombre for c in obj.cargo.all())
    mostrar_cargos.short_description = "Cargos"


@admin.register(GradoInstruccion)
class GradoInstruccionAdmin(admin.ModelAdmin):
    list_display = ("nombre",)
    search_fields = ("nombre",)


@admin.register(Cargo)
class CargoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "mostrar_grados")
    list_filter = ("grado",)
    search_fields = ("nombre",)

    def mostrar_grados(self, obj):
        return ", ".join(g.nombre for g in obj.grado.all())
    mostrar_grados.short_description = "Grados"


@admin.register(Funciones)
class FuncionesAdmin(admin.ModelAdmin):
    list_display = ("descripcion", "mostrar_cargos")
    list_filter = ("cargo",)
    search_fields = ("descripcion",)

    def mostrar_cargos(self, obj):
        return ", ".join(c.nombre for c in obj.cargo.all())
    mostrar_cargos.short_description = "Cargos"


from django.contrib import admin
from .models import Trabajador, GradoInstruccion, Cargo, Funciones, ConfiguracionPlantel


@admin.register(ConfiguracionPlantel)
class ConfiguracionPlantelAdmin(admin.ModelAdmin):
    list_display = ("nombre_plantel", "municipio", "estado", "rif")
    search_fields = ("nombre_plantel", "municipio", "estado", "rif")
    fieldsets = (
        ("Información General", {
            "fields": ("nombre_plantel", "direccion", "municipio", "parroquia", "estado", "rif")
        }),
        ("Director", {
            "fields": ("director_nombre", "director_cargo", "director_cedula")
        }),
        ("Talento Humano", {
            "fields": ("talento_nombre", "talento_cargo", "talento_cedula")
        }),
        ("Logos / Imágenes", {
            "fields": ("logo_izq", "logo_centro", "logo_der", "sello", "foto_plantel")
        }),
        ("Configuración adicional", {
            "fields": ("pie_texto", "sueldo")
        }),
    )


def _login_admin_con_bloqueo(request, extra_context=None):
    return redirect("adminlogin")


admin.site.login = _login_admin_con_bloqueo

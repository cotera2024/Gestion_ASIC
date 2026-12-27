from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from hospital.decorators import admin_protection
from hospital.forms.acceso import ASICSetPasswordForm
from hospital.views.acceso import contrasena, recuperacion, sesion
from hospital.views.publico import portada

urlpatterns = [
    path("logout/", sesion.CerrarSesionView.as_view(next_page=reverse_lazy("home")), name="logout"),
    path('cambiar_contraseña/', admin_protection(contrasena.cambiar_contraseña), name='cambiar_contraseña'),
    path("acceso/", sesion.admin_login_view, name="adminlogin"),
    path("adminlogin/", sesion.admin_login_view),
    path("adminsignup/", sesion.admin_signup_view, name="adminsignup"),
    path("adminclick/", portada.adminclick_view, name="adminclick"),
    path("afterlogin/", sesion.afterlogin_view, name="afterlogin"),
    path('no-autorizado/', sesion.no_autorizado, name='no_autorizado'),
    path("password_reset_by_username/", contrasena.reset_password_by_username, name="password_reset_by_username"),
    path("password_reset/", contrasena.CustomPasswordResetView.as_view(), name="password_reset"),
    path("password_reset/done/", auth_views.PasswordResetDoneView.as_view(template_name="pc/acceso/recuperar_contrasena_enviado.html"), name="password_reset_done"),
    path("reset/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
            template_name="pc/acceso/recuperar_contrasena_confirmar.html",
            form_class=ASICSetPasswordForm
        ), name="password_reset_confirm"),
    path("reset/done/", auth_views.PasswordResetCompleteView.as_view(template_name="pc/acceso/recuperar_contrasena_completado.html"), name="password_reset_complete"),
    path("descargar-llave/", recuperacion.descargar_llave_registro_view, name="descargar_llave_registro"),
    path("descargar-llave/archivo/", recuperacion.descargar_archivo_key_view, name="descargar_archivo_key"),
    path("recuperar-llave/", recuperacion.recuperar_por_llave_view, name="recuperar_por_llave"),
    path("recuperar-preguntas/", recuperacion.recuperar_por_preguntas_view, name="recuperar_por_preguntas"),
    path("establecer-clave/", recuperacion.establecer_nueva_clave_view, name="establecer_nueva_clave"),
]

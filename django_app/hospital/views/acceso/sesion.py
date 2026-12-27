import hashlib
import os
import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.contrib.auth.views import LogoutView
from django.shortcuts import redirect
from django.template.response import TemplateResponse as render

from asic_core.red_local import ip_del_cliente
from hospital.forms.acceso import AdminLoginForm, AdminSignupForm
from hospital.models import PerfilSeguridadUsuario
from hospital.nucleo.json_rapido import cargar_json_archivo


def admin_signup_view(request):
    admin_exists = Group.objects.filter(name="ADMIN", user__isnull=False).exists()
    if admin_exists:
        messages.error(request, "Registro deshabilitado: Ya existe un Administrador registrado en el sistema.")
        return redirect("adminlogin")

    if ip_del_cliente(request) not in ("127.0.0.1", "::1"):
        messages.error(request, "El primer administrador debe registrarse desde el equipo donde se instaló el sistema.")
        return redirect("adminlogin")

    form = AdminSignupForm()
    if request.method == "POST":
        form = AdminSignupForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data["password"])
            user.save()
            my_admin_group, _ = Group.objects.get_or_create(name="ADMIN")
            my_admin_group.user_set.add(user)

            p1 = form.cleaned_data.get("pregunta_1")
            r1 = form.cleaned_data.get("respuesta_1", "").strip().lower()
            p2 = form.cleaned_data.get("pregunta_2")
            r2 = form.cleaned_data.get("respuesta_2", "").strip().lower()

            k1 = secrets.token_hex(2).upper()
            k2 = secrets.token_hex(2).upper()
            k3 = secrets.token_hex(2).upper()
            recovery_key = f"ASIC-{k1}-{k2}-{k3}"
            recovery_key_hash = hashlib.sha256(recovery_key.encode()).hexdigest()

            from django.contrib.auth.hashers import make_password
            h1 = make_password(r1)
            h2 = make_password(r2)

            PerfilSeguridadUsuario.objects.update_or_create(
                user=user,
                defaults={
                    "pregunta_1": p1,
                    "respuesta_1_hash": h1,
                    "pregunta_2": p2,
                    "respuesta_2_hash": h2,
                    "recovery_key_hash": recovery_key_hash,
                }
            )

            request.session["pending_recovery_key"] = recovery_key
            request.session["pending_recovery_username"] = user.username

            return redirect("descargar_llave_registro")
    admin_exists = Group.objects.filter(name="ADMIN", user__isnull=False).exists()
    return render(request, "pc/acceso/registro_administrador.html", {"form": form, "admin_exists": admin_exists})


@login_required(login_url="adminlogin")
def afterlogin_view(request):
    storage = messages.get_messages(request)
    for _ in storage:
        pass
    from hospital.servicios.personalizacion import pantalla_inicio_de
    return redirect(pantalla_inicio_de(request.user))


def no_autorizado(request):
    return render(request, "pc/base/no_autorizado.html")


def admin_login_view(request):
    from django.core.cache import cache
    from hospital.servicios.seguridad.bitacora import obtener_ip_cliente
    from hospital.servicios.seguridad.bloqueos import limpiar_intentos_login, verificar_bloqueo
    from hospital.models import ClientSettings

    puede_recuperar_correo = False
    try:
        config_path = os.path.join(settings.BASE_DIR, 'core_config', 'data', 'system_config.json')
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                sys_cfg = cargar_json_archivo(f)
                if sys_cfg.get("online") == "enabled":
                    cfg = ClientSettings.objects.first()
                    if cfg and cfg.smtp_email and cfg.smtp_password_encrypted:
                        puede_recuperar_correo = True
    except Exception:
        puede_recuperar_correo = False

    permitir_registro = not Group.objects.filter(name="ADMIN", user__isnull=False).exists()

    ip = obtener_ip_cliente(request)
    username_post = request.POST.get("username", "").strip() if request.method == "POST" else ""

    bloqueado, minutos, segundos = verificar_bloqueo(ip=ip, username=username_post)
    bloqueo_ip_total = bool(cache.get(f"sec_blocked_{ip}"))
    if bloqueado:
        return render(request, "pc/acceso/inicio_sesion.html", {
            "form": AdminLoginForm(),
            "puede_recuperar_correo": puede_recuperar_correo,
            "permitir_registro": permitir_registro,
            "bloqueo_activo": True,
            "bloqueo_minutos": minutos,
            "bloqueo_segundos": segundos,
            "bloqueo_ip_total": bloqueo_ip_total,
            "bloqueo_usuario": username_post,
        })

    form = AdminLoginForm(request, data=request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            user = form.get_user()
            bloq_u, mins_u, segs_u = verificar_bloqueo(ip=ip, username=user.username)
            if bloq_u:
                return render(request, "pc/acceso/inicio_sesion.html", {
                    "form": AdminLoginForm(),
                    "puede_recuperar_correo": puede_recuperar_correo,
                    "permitir_registro": permitir_registro,
                    "bloqueo_activo": True,
                    "bloqueo_minutos": mins_u,
                    "bloqueo_segundos": segs_u,
                    "bloqueo_ip_total": bool(cache.get(f"sec_blocked_{ip}")),
                    "bloqueo_usuario": user.username,
                })

            login(request, user)
            limpiar_intentos_login(ip=ip, username=user.username)
            storage = messages.get_messages(request)
            for _ in storage:
                pass
            return redirect("afterlogin")
        else:
            bloqueado_post, mins_post, segs_post = verificar_bloqueo(ip=ip, username=username_post)
            if bloqueado_post:
                return render(request, "pc/acceso/inicio_sesion.html", {
                    "form": AdminLoginForm(),
                    "puede_recuperar_correo": puede_recuperar_correo,
                    "permitir_registro": permitir_registro,
                    "bloqueo_activo": True,
                    "bloqueo_minutos": mins_post,
                    "bloqueo_segundos": segs_post,
                    "bloqueo_ip_total": bool(cache.get(f"sec_blocked_{ip}")),
                    "bloqueo_usuario": username_post,
                })
            else:
                fails_ip = cache.get(f"sec_fails_{ip}", 0)
                fails_user = cache.get(f"sec_fails_user_{username_post.lower()}", 0) if username_post else 0
                max_fails = max(fails_ip, fails_user)
                restantes = max(0, 3 - max_fails)
                if restantes > 0:
                    messages.error(request, f"Usuario o contraseña incorrectos. Le quedan {restantes} intento(s) antes del bloqueo temporal.")
                else:
                    messages.error(request, "Usuario o contraseña incorrectos.")

    return render(request, "pc/acceso/inicio_sesion.html", {
        "form": form,
        "puede_recuperar_correo": puede_recuperar_correo,
        "permitir_registro": permitir_registro,
        "bloqueo_activo": False,
        "bloqueo_minutos": 0,
        "bloqueo_segundos": 0,
    })


class CerrarSesionView(LogoutView):
    http_method_names = ["get", "post", "options"]

    def get(self, request, *args, **kwargs):
        return self.post(request, *args, **kwargs)

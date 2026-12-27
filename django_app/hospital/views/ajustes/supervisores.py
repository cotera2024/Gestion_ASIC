import logging
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import Group, User
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse as render
from django.views.decorators.http import require_POST

from hospital.decorators import es_admin
from hospital.forms.acceso import ASICSetPasswordForm
from hospital.forms.ajustes import CrearSupervisorForm

logger = logging.getLogger(__name__)


def _registrar_evento_supervisor(request, severidad, accion, descripcion, detalles):
    try:
        from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
        from hospital.servicios.seguridad.constantes import MOD_AUTH
        registrar_evento_seguridad(
            request=request,
            modulo=MOD_AUTH,
            severidad=severidad,
            accion=accion,
            descripcion=descripcion,
            usuario=request.user,
            detalles=detalles,
        )
    except Exception:
        logger.warning("No se pudo registrar el evento en la bitácora", exc_info=True)


@login_required
@user_passes_test(es_admin)
def crear_supervisor(request):
    if request.method == "POST":
        form = CrearSupervisorForm(request.POST)
        if form.is_valid():
            usuario = form.save(commit=False)
            usuario.set_password(form.cleaned_data["password"])
            usuario.save()
            supervisor_group, _ = Group.objects.get_or_create(name="Supervisor")
            usuario.groups.add(supervisor_group)
            from hospital.servicios.seguridad.constantes import SEV_INFO
            _registrar_evento_supervisor(
                request,
                SEV_INFO,
                "CREACION_SUPERVISOR",
                f"El administrador '{request.user.username}' creó la cuenta del supervisor '{usuario.username}'",
                {"supervisor_creado": usuario.username},
            )
            messages.success(request, f"Supervisor {usuario.username} creado correctamente.")
            return redirect("panel_supervisores")
        else:
            messages.error(request, "Por favor corrija los errores en el formulario.")
    else:
        form = CrearSupervisorForm()
    context = {"form": form, "titulo": "Crear Supervisor"}
    return render(request, "pc/ajustes/crear_supervisor.html", context)


@login_required
@user_passes_test(es_admin)
def listar_supervisores(request):
    grupo_supervisor, _ = Group.objects.get_or_create(name="Supervisor")
    supervisores = grupo_supervisor.user_set.all().order_by("-is_active", "username")
    return render(request, "pc/ajustes/listar_supervisores.html", {"supervisores": supervisores})


@login_required
@user_passes_test(es_admin)
def panel_supervisores(request):
    grupo_supervisor, _ = Group.objects.get_or_create(name="Supervisor")
    supervisores = grupo_supervisor.user_set.all().order_by("-is_active", "username")
    if request.method == "POST" and "crear_supervisor" in request.POST:
        form = CrearSupervisorForm(request.POST)
        if form.is_valid():
            usuario = form.save(commit=False)
            usuario.set_password(form.cleaned_data["password"])
            usuario.save()
            usuario.groups.add(grupo_supervisor)
            from hospital.servicios.seguridad.constantes import SEV_INFO
            _registrar_evento_supervisor(
                request,
                SEV_INFO,
                "CREACION_SUPERVISOR",
                f"El administrador '{request.user.username}' creó la cuenta del supervisor '{usuario.username}'",
                {"supervisor_creado": usuario.username},
            )
            messages.success(request, f"Supervisor {usuario.username} creado correctamente.")
            return redirect("panel_supervisores")
        else:
            messages.error(request, "Por favor corrija los errores indicados en el formulario.")
    else:
        form = CrearSupervisorForm()
    return render(
        request,
        "pc/ajustes/panel_supervisores.html",
        {"supervisores": supervisores, "form": form},
    )


@login_required
@user_passes_test(es_admin)
@require_POST
def toggle_supervisor(request, user_id):
    usuario = get_object_or_404(User, id=user_id)
    if usuario.is_superuser or not usuario.groups.filter(name="Supervisor").exists():
        messages.error(request, "La cuenta seleccionada no corresponde a un supervisor modificable.")
        return redirect("panel_supervisores")

    usuario.is_active = not usuario.is_active
    usuario.save(update_fields=["is_active"])
    estado_txt = "activó" if usuario.is_active else "desactivó"
    accion = "ACTIVACION_SUPERVISOR" if usuario.is_active else "DESACTIVACION_SUPERVISOR"
    from hospital.servicios.seguridad.constantes import SEV_INFO, SEV_WARNING
    _registrar_evento_supervisor(
        request,
        SEV_INFO if usuario.is_active else SEV_WARNING,
        accion,
        f"El administrador '{request.user.username}' {estado_txt} la cuenta del supervisor '{usuario.username}'",
        {"supervisor": usuario.username, "is_active": usuario.is_active},
    )
    messages.success(
        request,
        f"Supervisor {usuario.username} {'activado' if usuario.is_active else 'desactivado'} correctamente.",
    )
    return redirect("panel_supervisores")


@login_required
@user_passes_test(es_admin)
@require_POST
def restablecer_clave_supervisor(request, user_id):
    usuario = get_object_or_404(User, id=user_id)
    es_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if usuario.is_superuser or not usuario.groups.filter(name="Supervisor").exists():
        msg = "La cuenta seleccionada no corresponde a un supervisor modificable."
        if es_ajax:
            return JsonResponse({"ok": False, "error": msg}, status=403)
        messages.error(request, msg)
        return redirect("panel_supervisores")

    form = ASICSetPasswordForm(usuario, request.POST)
    if form.is_valid():
        form.save()
        from hospital.servicios.seguridad.constantes import SEV_WARNING
        _registrar_evento_supervisor(
            request,
            SEV_WARNING,
            "RESETEO_CLAVE_SUPERVISOR",
            f"El administrador '{request.user.username}' restableció la contraseña del supervisor '{usuario.username}'",
            {"supervisor": usuario.username},
        )
        msg = f"Contraseña de {usuario.username} restablecida correctamente."
        if es_ajax:
            return JsonResponse({"ok": True, "mensaje": msg})
        messages.success(request, msg)
        return redirect("panel_supervisores")

    primer_error = next(iter(form.errors.values()))[0] if form.errors else "Contraseña no válida."
    if es_ajax:
        return JsonResponse({"ok": False, "error": primer_error}, status=400)
    messages.error(request, primer_error)
    return redirect("panel_supervisores")


@login_required
@user_passes_test(es_admin)
@require_POST
def eliminar_supervisor(request, user_id):
    usuario = get_object_or_404(User, id=user_id)
    if usuario.is_superuser or not usuario.groups.filter(name="Supervisor").exists():
        messages.error(request, "Solo se pueden eliminar cuentas del grupo Supervisor.")
        return redirect("panel_supervisores")

    nombre_sup = usuario.username
    usuario.delete()
    from hospital.servicios.seguridad.constantes import SEV_WARNING
    _registrar_evento_supervisor(
        request,
        SEV_WARNING,
        "ELIMINACION_SUPERVISOR",
        f"El administrador '{request.user.username}' eliminó al supervisor '{nombre_sup}'",
        {"supervisor_eliminado": nombre_sup},
    )
    messages.success(request, f"Supervisor {nombre_sup} eliminado correctamente.")
    return redirect("panel_supervisores")

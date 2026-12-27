from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.template.response import TemplateResponse as render

from hospital.forms.notificaciones import ConfiguracionNotificacionesForm
from hospital.models import ConfiguracionNotificaciones
from hospital.servicios.notificaciones.alertas import generar_notificaciones


@login_required
def configurar_notificaciones(request):
    config, created = ConfiguracionNotificaciones.objects.get_or_create(id=1)
    if request.method == "POST":
        form = ConfiguracionNotificacionesForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            generar_notificaciones(forzar=True)
            messages.success(request, "Configuración guardada y alertas actualizadas.")
            return redirect("configurar_notificaciones")
        else:
            messages.error(request, "Por favor corrija los errores indicados en el formulario.")
    else:
        form = ConfiguracionNotificacionesForm(instance=config)
    return render(request, "pc/notificaciones/configurar_notificaciones.html", {"form": form})

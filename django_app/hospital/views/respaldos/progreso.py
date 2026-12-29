import os

from django.db.utils import OperationalError, ProgrammingError
from django.http import JsonResponse

from hospital.nucleo.json_rapido import de_json
from hospital.servicios.respaldos.progreso import get_progress_file, validar_token_progreso


def _resolver_usuario_autorizado(request):
    # Al restaurar la base de datos se reemplazan o reinician las tablas de sesión
    # (django_session) a mitad del polling. Por eso antes se aceptaba ?user_id= sin
    # sesión, lo que dejaba el progreso expuesto a cualquiera en la red local.
    # Ahora aceptamos un token HMAC temporal firmado con SECRET_KEY (emitido al cargar
    # la pantalla de respaldos) o una sesión activa de administrador.
    token = request.GET.get("token")
    if token:
        user_id = validar_token_progreso(token)
        if user_id is not None:
            return user_id
        # Si el token venció (ej. pestaña abierta >2 h), seguimos para validar si aún hay sesión ADMIN viva.

    try:
        usuario = request.user
        if usuario.is_authenticated and (
            usuario.is_superuser or usuario.groups.filter(name="ADMIN").exists()
        ):
            return usuario.id
    except (ProgrammingError, OperationalError, AttributeError):
        return None
    return None


def get_progress(request):
    user_id = _resolver_usuario_autorizado(request)
    if user_id is None:
        return JsonResponse({"status": "error", "message": "Acceso no autorizado"}, status=403)

    data = {"message": "Esperando...", "percent": 0, "status": "waiting"}
    prog_file = get_progress_file(user_id)

    try:
        if os.path.exists(prog_file):
            with open(prog_file, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if content:
                    data = de_json(content)
    except (OSError, ValueError):
        pass

    return JsonResponse(data)

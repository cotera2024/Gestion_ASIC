import os

from django.db.utils import ProgrammingError
from django.http import JsonResponse

from hospital.nucleo.json_rapido import de_json
from hospital.servicios.respaldos.progreso import get_progress_file


def get_progress(request):
    user_id = None

    try:
        if request.user.is_authenticated:
            user_id = request.user.id
    except (ProgrammingError, AttributeError):
        pass

    if user_id is None:
        user_id = request.GET.get('user_id')
        if user_id:
            try:
                user_id = int(user_id)
            except (ValueError, TypeError):
                user_id = None

    if user_id is None:
        return JsonResponse({"status": "error", "message": "No se pudo identificar el usuario"}, status=400)

    data = {"message": "Esperando...", "percent": 0, "status": "waiting"}
    prog_file = get_progress_file(user_id)

    try:
        if os.path.exists(prog_file):
            with open(prog_file, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if content:
                    data = de_json(content)
    except Exception:
        pass

    return JsonResponse(data)

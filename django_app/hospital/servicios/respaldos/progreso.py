import logging
import os
import tempfile
import time

from django.core.cache import cache
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner

from hospital.nucleo.json_rapido import guardar_json_archivo

logger = logging.getLogger(__name__)

_SAL_TOKEN_PROGRESO = "respaldo-progreso"
_VIDA_TOKEN_PROGRESO_SEGUNDOS = 7200


def generar_token_progreso(user_id) -> str:
    signer = TimestampSigner(salt=_SAL_TOKEN_PROGRESO)
    return signer.sign(str(int(user_id)))


def validar_token_progreso(token, max_age=_VIDA_TOKEN_PROGRESO_SEGUNDOS):
    if not token:
        return None
    signer = TimestampSigner(salt=_SAL_TOKEN_PROGRESO)
    try:
        valor = signer.unsign(str(token), max_age=max_age)
        return int(valor)
    except (BadSignature, SignatureExpired, ValueError, TypeError):
        return None


def explicar_error_de_restauracion(error):
    texto = str(error)
    if any(marca in texto.lower() for marca in ("bad hmac", "not a zip", "bad magic", "bad crc", "no item named", "truncated")):
        return "El archivo está dañado o no es un respaldo de este sistema."
    return texto


def get_progress_file(user_id):
    return os.path.join(tempfile.gettempdir(), f"backup_progress_{user_id}.json")


def update_task_state_cloud(tid, pct, msg, status="running", error_msg=None, result_info=None):
    if pct >= 100:
        status = "finished"
    cache.set(
        f"task_progress_{tid}",
        {"percent": int(pct), "message": msg, "status": status, "error": error_msg, "result_info": result_info},
        timeout=3600,
    )


def update_progress_local(user_id, step_msg, percent=None, prog_id="backup", status=None, is_hybrid_request=False):
    logger.info(f"Local Progress (user {user_id}): {step_msg} ({percent}%)")
    texto = str(step_msg or "")
    if status is None:
        es_error = texto.lstrip().lower().startswith("error")
        status_final = "error" if es_error else ("finished" if (percent or 0) >= 100 else "running")
    else:
        status_final = status
    try:
        data = {
            "id": prog_id,
            "message": texto,
            "percent": percent if percent is not None else 0,
            "ts": time.time(),
            "status": status_final,
            "is_hybrid_request": bool(is_hybrid_request),
        }
        prog_file = get_progress_file(user_id)
        with open(prog_file, "w", encoding="utf-8") as f:
            guardar_json_archivo(data, f)
            f.flush()
            os.fsync(f.fileno())
    except OSError:
        pass

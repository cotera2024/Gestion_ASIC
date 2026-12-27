from datetime import date

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse as render
from django.utils import timezone
from django.utils.timesince import timesince

from hospital.servicios.notificaciones.resumen import invalidar_resumen_de_notificaciones, resumen_de_notificaciones
from hospital.models import ConfiguracionNotificaciones, Notificacion, Trabajador
from hospital.nucleo.fechas import calcular_lapso


@login_required
def notificaciones(request):
    config = ConfiguracionNotificaciones.objects.first()
    if not config:
        edad_hombre, edad_mujer = 60, 55
    else:
        edad_hombre, edad_mujer = (
            config.edad_jubilacion_hombre,
            config.edad_jubilacion_mujer,
        )
    notis_list = list(Notificacion.objects.order_by("-fecha_creacion")[:50])

    todos_tids = set()
    for n in notis_list:
        if n.tipo != "backup" and isinstance(n.detalle_ids, list):
            for tid in n.detalle_ids:
                if tid is not None:
                    todos_tids.add(tid)

    hoy = timezone.localdate()
    trab_datos = {}
    if todos_tids:
        qs_trab = Trabajador.objects.filter(id__in=todos_tids).only(
            "id",
            "_nombres_encrypted",
            "_apellidos_encrypted",
            "_cedula_encrypted",
            "fecha_nacimiento",
            "sexo",
            "estatus",
            "fecha_egreso",
            "_motivo_egreso_encrypted",
        )
        for t in qs_trab:
            trab_datos[t.id] = {
                "nombres": t.nombres,
                "apellidos": t.apellidos,
                "cedula": t.cedula,
                "fecha_nacimiento": t.fecha_nacimiento,
                "edad": calcular_lapso(t.fecha_nacimiento),
                "sexo": t.sexo,
                "estatus": (t.estatus or "").lower().strip(),
                "fecha_egreso": t.fecha_egreso,
                "motivo_egreso": t.motivo_egreso,
                "dias_en_estado": max(0, (hoy - t.fecha_egreso).days) if t.fecha_egreso else None,
            }

    lista_notis = []
    for n in notis_list:
        titulo_lower = (n.titulo or "").lower()
        if n.tipo == "jubilacion":
            if "próxima" in titulo_lower or "preventiva" in titulo_lower:
                level = "info"
                icon = "fas fa-hourglass-half"
                priority = "Previa Jubilación"
            else:
                level = "warn"
                icon = "fas fa-user-clock"
                priority = "Jubilación"
        elif n.tipo == "reposo":
            if "+30" in n.titulo or "prolongado" in titulo_lower:
                level = "error"
                icon = "fas fa-user-injured"
                priority = "Alerta Médica (+30d)"
            else:
                level = "info"
                icon = "fas fa-bed"
                priority = "Medio"
        elif n.tipo == "suspendidos":
            level = "error"
            icon = "fas fa-ban"
            priority = "Alto"
        elif n.tipo == "cumpleanos":
            level = "success"
            icon = "fas fa-birthday-cake"
            priority = "Hoy"
        elif n.tipo == "backup":
            if "advertencia" in titulo_lower or "sin respaldo" in titulo_lower or "7+" in n.titulo:
                level = "error"
                icon = "fas fa-exclamation-triangle"
                priority = "Crítico (+7d)"
            else:
                level = "info"
                icon = "fas fa-shield-alt"
                priority = "Sistema"
        elif n.tipo == "seguridad":
            if "smtp" in titulo_lower or "correo" in titulo_lower:
                level = "error"
                icon = "fas fa-envelope-open-text"
                priority = "Falla Correo"
            else:
                es_critico = any(w in titulo_lower for w in ["bloqueado", "bloqueo", "crítico", "critico", "fuerza bruta", "intentos fallidos", "ataque"])
                level = "error" if es_critico else "warn"
                icon = "fas fa-user-lock" if es_critico else "fas fa-shield-virus"
                priority = "Crítico" if es_critico else "Seguridad"
        else:
            level = "success"
            icon = "fas fa-info-circle"
            priority = "Info"

        detalles = []
        detalle_backup = None
        has_backup_details = False
        message_display = n.mensaje

        raw_details = n.detalle_ids

        if n.tipo == "backup":
            if isinstance(raw_details, dict) and raw_details.get("tipo_detalle") == "backup":
                detalle_backup = raw_details
                has_backup_details = True
            elif ". Personal:" in (n.mensaje or ""):
                import re
                partes = n.mensaje.split(". Personal:")
                message_display = partes[0] + "."
                resto = "Personal:" + partes[1]

                p_total = re.search(r"Personal:\s*(\d+)", resto)
                p_act = re.search(r"\((\d+)\s*activos\)", resto)
                notic = re.search(r"Noticias:\s*(\d+)", resto)
                planil = re.search(r"Planillas:\s*(\d+)", resto)
                tamano = re.search(r"\(([\d\.]+)\s*MB\)", n.mensaje)

                detalle_backup = {
                    "tipo_detalle": "backup",
                    "personal_total": int(p_total.group(1)) if p_total else 0,
                    "personal_activos": int(p_act.group(1)) if p_act else 0,
                    "noticias": int(notic.group(1)) if notic else 0,
                    "planillas": int(planil.group(1)) if planil else 0,
                    "tamano_mb": tamano.group(1) if tamano else "",
                    "destino": "Almacenamiento Local"
                }
                has_backup_details = True

        elif isinstance(raw_details, list) and raw_details:
            estatus_esperado = {
                "reposo": "reposo",
                "suspendidos": "suspendido",
                "jubilacion": "activo",
            }.get(n.tipo)
            for tid in raw_details:
                td = trab_datos.get(tid)
                if not td:
                    continue
                if estatus_esperado and td["estatus"] != estatus_esperado:
                    continue
                fecha_nac = td["fecha_nacimiento"]
                edad_meta = edad_hombre if td["sexo"] == "M" else edad_mujer
                fecha_meta = None
                extra_jubi = ""
                if n.tipo == "jubilacion" and fecha_nac:
                    try:
                        fecha_meta = date(
                            fecha_nac.year + edad_meta,
                            fecha_nac.month,
                            fecha_nac.day,
                        )
                    except ValueError:
                        if fecha_nac.month == 2 and fecha_nac.day == 29:
                            fecha_meta = date(fecha_nac.year + edad_meta, 2, 28)
                        else:
                            fecha_meta = None
                    except Exception:
                        fecha_meta = None

                    if fecha_meta:
                        dias_rest = (fecha_meta - hoy).days
                        if dias_rest > 0:
                            meses_aprox = max(1, round(dias_rest / 30.4))
                            extra_jubi = f"Faltan aprox. {dias_rest} días (~{meses_aprox} meses) para cumplir la edad ({fecha_meta.strftime('%d/%m/%Y')})"
                        elif dias_rest == 0:
                            extra_jubi = f"Cumple la edad de jubilación hoy ({fecha_meta.strftime('%d/%m/%Y')})"
                        else:
                            extra_jubi = f"Edad de jubilación alcanzada hace {abs(dias_rest)} días ({fecha_meta.strftime('%d/%m/%Y')})"
                mostrar_estado = n.tipo in ("reposo", "suspendidos")
                detalles.append(
                    {
                        "nombres": td["nombres"],
                        "apellidos": td["apellidos"],
                        "cedula": td["cedula"],
                        "edad": td["edad"],
                        "sexo": td["sexo"],
                        "mensaje_jubilacion": extra_jubi,
                        "motivo_egreso": td["motivo_egreso"] if mostrar_estado else "",
                        "dias_en_estado": td["dias_en_estado"] if mostrar_estado else None,
                    }
                )
        lista_notis.append(
            {
                "id": n.id,
                "tipo": n.tipo,
                "title": n.titulo,
                "message": message_display,
                "unread": not n.leido,
                "level": level,
                "icon": icon,
                "priority": priority,
                "items_detalle": detalles,
                "detalle_backup": detalle_backup,
                "has_backup_details": has_backup_details,
                "count": len(detalles),
                "time_ago": timesince(n.fecha_creacion).split(",")[0] + " antes",
            }
        )
    cantidad_nuevas = Notificacion.objects.filter(leido=False).count()
    try:
        if resumen_de_notificaciones()[0] != cantidad_nuevas:
            invalidar_resumen_de_notificaciones()
    except Exception:
        pass
    return render(
        request,
        "pc/notificaciones/bandeja_notificaciones.html",
        {"notifications": lista_notis, "cantidad_notificaciones": cantidad_nuevas},
    )


@login_required
def marcar_leida(request, pk):
    if request.method == "POST":
        n = get_object_or_404(Notificacion, pk=pk)
        if not n.leido:
            n.leido = True
            n.save()
        invalidar_resumen_de_notificaciones()
        restantes_sin_leer = Notificacion.objects.filter(leido=False).count()
        return JsonResponse({"ok": True, "restantes_sin_leer": restantes_sin_leer})
    return JsonResponse({"error": "Método no permitido"}, status=405)


@login_required
def marcar_leida_todas(request):
    if request.method == "POST":
        Notificacion.objects.filter(leido=False).update(leido=True)
        invalidar_resumen_de_notificaciones()
        return JsonResponse({"ok": True, "restantes_sin_leer": 0})
    return JsonResponse({"error": "Método no permitido"}, status=405)


@login_required
def borrar_notificacion(request, pk):
    if request.method == "POST":
        n = get_object_or_404(Notificacion, pk=pk)
        n.delete()
        invalidar_resumen_de_notificaciones()
        restantes_sin_leer = Notificacion.objects.filter(leido=False).count()
        return JsonResponse({"ok": True, "restantes_sin_leer": restantes_sin_leer})
    return JsonResponse({"error": "Método no permitido"}, status=405)


@login_required
def borrar_todas_notificaciones(request):
    if request.method == "POST":
        eliminadas, _ = Notificacion.objects.exclude(tipo="seguridad").delete()
        preservadas_seguridad = Notificacion.objects.filter(tipo="seguridad").count()
        restantes_sin_leer = Notificacion.objects.filter(leido=False).count()
        invalidar_resumen_de_notificaciones()
        return JsonResponse({
            "ok": True,
            "eliminadas": eliminadas,
            "preservadas_seguridad": preservadas_seguridad,
            "restantes_sin_leer": restantes_sin_leer,
        })
    return JsonResponse({"error": "Método no permitido"}, status=405)

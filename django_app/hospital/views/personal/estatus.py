import logging

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from hospital.models import Trabajador
from hospital.servicios.correo.trabajador import enviar_correo_cambio_estatus_en_hilo
from hospital.nucleo.fechas import calcular_lapso
from hospital.nucleo.reglas import validar_motivo

logger = logging.getLogger(__name__)


def _cambiar_estatus_con_motivo(request, trabajador_id, estatus, aviso_motivo, mensaje_exito, destino):
    if request.method != "POST":
        return redirect("listar_trabajadores")

    trabajador = get_object_or_404(Trabajador, id=trabajador_id)
    motivo = request.POST.get("motivo_egreso", "").strip()

    if not motivo:
        messages.error(request, aviso_motivo)
        return redirect("listar_trabajadores")
    try:
        validar_motivo(motivo)
    except ValidationError as e:
        messages.error(request, e.messages[0])
        return redirect("listar_trabajadores")

    estatus_anterior = trabajador.estatus
    trabajador.estatus = estatus
    trabajador.motivo_egreso = motivo
    trabajador.fecha_egreso = timezone.now().date()
    trabajador.save()

    if estatus_anterior != trabajador.estatus:
        enviar_correo_cambio_estatus_en_hilo(trabajador, estatus_anterior, trabajador.estatus)

    logger.info(f"Trabajador {trabajador.id}: {estatus_anterior} -> {estatus}. Motivo: {motivo}")
    messages.success(request, mensaje_exito.format(nombres=trabajador.nombres))
    return redirect(destino)


def suspender_trabajador(request, trabajador_id):
    return _cambiar_estatus_con_motivo(request, trabajador_id, "suspendido", "Debe ingresar un motivo de suspensión.", "{nombres} ha sido suspendido.", "listar_suspendidos")


def reposar_trabajador(request, trabajador_id):
    return _cambiar_estatus_con_motivo(request, trabajador_id, "reposo", "Debe ingresar un motivo de reposo.", "{nombres} pasó a reposo.", "trabajadores_reposos")


def incapacitar_trabajador(request, trabajador_id):
    return _cambiar_estatus_con_motivo(request, trabajador_id, "incapacitado", "Debe ingresar un motivo.", "{nombres} ahora está incapacitado.", "listar_trabajadores")


def egresar_trabajador(request, trabajador_id):
    return _cambiar_estatus_con_motivo(request, trabajador_id, "egresado", "Debe ingresar un motivo de egreso.", "{nombres} egresado correctamente.", "listar_trabajadores")


@require_POST
def reincorporar_trabajador(request, trabajador_id):
    trabajador = get_object_or_404(Trabajador, id=trabajador_id)

    estatus_anterior = trabajador.estatus
    trabajador.estatus = "activo"
    trabajador.motivo_egreso = "Reincorporación"
    trabajador.fecha_egreso = timezone.now().date()
    trabajador.save()

    if estatus_anterior != trabajador.estatus:
        enviar_correo_cambio_estatus_en_hilo(trabajador, estatus_anterior, trabajador.estatus)

    full_name = f"{trabajador.nombres} {trabajador.apellidos}"
    messages.success(request, f"El trabajador {full_name} fue reincorporado correctamente.")
    logger.info(f"Trabajador {trabajador.id} reincorporado. {estatus_anterior} -> activo.")

    return redirect("listar_trabajadores")


@require_POST
def fallecer_trabajador(request, id):
    trabajador = get_object_or_404(Trabajador, id=id)

    estatus_anterior = trabajador.estatus
    motivo_personalizado = request.POST.get("motivo_egreso", "").strip()
    try:
        validar_motivo(motivo_personalizado)
    except ValidationError as e:
        messages.error(request, e.messages[0])
        return redirect("listar_trabajadores")
    trabajador.estatus = "fallecido"
    trabajador.fecha_egreso = timezone.now().date()
    trabajador.motivo_egreso = motivo_personalizado if motivo_personalizado else "Fallecimiento"
    trabajador.save()

    if estatus_anterior != trabajador.estatus:
        enviar_correo_cambio_estatus_en_hilo(trabajador, estatus_anterior, trabajador.estatus)

    full_name = f"{trabajador.nombres} {trabajador.apellidos}"
    messages.success(request, f"El trabajador {full_name} fue marcado como fallecido.")
    return redirect("listar_trabajadores")


@require_POST
def jubilar_trabajador(request, id):
    trabajador = get_object_or_404(Trabajador, id=id)

    hoy = timezone.now().date()
    if not trabajador.fecha_nacimiento:
        messages.error(request, f"{trabajador.nombres} no tiene fecha de nacimiento registrada para validar la jubilación.")
        return redirect("listar_trabajadores")
    edad = calcular_lapso(trabajador.fecha_nacimiento)
    sexo = trabajador.sexo

    if sexo == "M" and edad < 60:
        messages.error(request, f"{trabajador.nombres} tiene {edad} años. Le faltan {60 - edad} para la jubilación (Hombres: 60).")
        return redirect("listar_trabajadores")
    if sexo == "F" and edad < 55:
        messages.error(request, f"{trabajador.nombres} tiene {edad} años. Le faltan {55 - edad} para la jubilación (Mujeres: 55).")
        return redirect("listar_trabajadores")

    motivo_personalizado = request.POST.get("motivo_egreso", "").strip()
    if motivo_personalizado:
        try:
            validar_motivo(motivo_personalizado)
        except ValidationError as e:
            messages.error(request, e.messages[0])
            return redirect("listar_trabajadores")

    estatus_anterior = trabajador.estatus
    trabajador.estatus = "jubilado"
    trabajador.motivo_egreso = motivo_personalizado if motivo_personalizado else "Jubilación"
    trabajador.fecha_egreso = hoy
    trabajador.save()

    if estatus_anterior != trabajador.estatus:
        enviar_correo_cambio_estatus_en_hilo(trabajador, estatus_anterior, trabajador.estatus)

    messages.success(request, f"El trabajador {trabajador.nombres} {trabajador.apellidos} fue jubilado exitosamente.")
    return redirect("listar_trabajadores")

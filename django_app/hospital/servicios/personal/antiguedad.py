from hospital.models import Trabajador
from hospital.nucleo.bitacora_archivo import registrar_log
from hospital.nucleo.fechas import calcular_lapso
from hospital.servicios.personal.listados import invalidar_cache_trabajadores_afectados


def actualizar_edad_masiva():
    updates = []
    for t in Trabajador.objects.only('id', 'fecha_nacimiento', 'edad', 'estatus'):
        edad_real = calcular_lapso(t.fecha_nacimiento)
        if t.edad != edad_real:
            t.edad = edad_real
            updates.append(t)

    if updates:
        Trabajador.objects.bulk_update(updates, ['edad'], batch_size=100)
        invalidar_cache_trabajadores_afectados(updates)
        registrar_log(f"Edades actualizadas: {len(updates)}.")


# egresado jubilado y fallecido no trabajan obvio pero el de reposo y suspendido aun estan en nomina ni modo q un fallecido venga a trabajar
def actualizar_años_servicio():
    qs = Trabajador.objects.filter(
        estatus__in=["activo", "reposo", "suspendido"],
        fecha_ingreso__isnull=False,
    ).only('id', 'fecha_ingreso', 'años_servicio', 'estatus')

    updates = []
    for t in qs:
        antiguedad_real = calcular_lapso(t.fecha_ingreso)
        if t.años_servicio != antiguedad_real:
            t.años_servicio = antiguedad_real
            updates.append(t)

    if updates:
        Trabajador.objects.bulk_update(updates, ['años_servicio'], batch_size=100)
        invalidar_cache_trabajadores_afectados(updates)
        registrar_log(f"Años de servicio actualizados: {len(updates)}.")

from django.db.models import Count, Q

from hospital.cache.cifrada import guardar_cifrado, leer_cifrado
from hospital.cache.claves import CACHE_KEY_GRAFICA
from hospital.models import Trabajador
from hospital.servicios.reportes.filtros import Q_CONTRATADO, Q_FIJO


def obtener_data_grafica(forzar_recarga=False):
    if not forzar_recarga:
        data = leer_cifrado(CACHE_KEY_GRAFICA)
        if data:
            return data


    totales = Trabajador.objects.aggregate(
        total=Count("id"),
        activos=Count("id", filter=Q(estatus="activo")),
        egresados=Count("id", filter=Q(estatus="egresado")),
        jubilados=Count("id", filter=Q(estatus="jubilado")),
        fallecidos=Count("id", filter=Q(estatus="fallecido")),
        incapacitados=Count("id", filter=Q(estatus="incapacitado")),
        reposo=Count("id", filter=Q(estatus="reposo")),
        suspendidos=Count("id", filter=Q(estatus="suspendido")),
        fijos=Count("id", filter=Q(estatus="activo") & Q_FIJO),
        contratados=Count("id", filter=Q(estatus="activo") & Q_CONTRATADO),
        obreros=Count("id", filter=Q(estatus="activo", tipo_personal__icontains="obrero")),
        empleados=Count("id", filter=Q(estatus="activo", tipo_personal__icontains="empleado")),
        alto_nivel=Count("id", filter=Q(estatus="activo", tipo_personal__icontains="alto nivel")),
        fmba=Count("id", filter=Q(estatus="activo", dependencia__icontains="barrio adentro")),
        gob=Count("id", filter=Q(estatus="activo", dependencia__icontains="gobernacion")),
        drsg=Count("id", filter=Q(estatus="activo", dependencia__icontains="drsg")),
    )

    t_activos = totales["activos"] or 1
    t_total = totales["total"] or 1

    def calc_pct(val, base):
        num = (val / base) * 100 if base > 0 else 0
        return {"css": f"{num:.1f}".replace(",", "."), "txt": f"{num:.1f}", "num": round(num, 1)}

    eg_raw = Trabajador.objects.values("estatus").annotate(
        m=Count("id", filter=Q(sexo="M")),
        f=Count("id", filter=Q(sexo="F"))
    )
    eg_dict = {x["estatus"].lower(): x for x in eg_raw if x["estatus"]}

    tp_raw = Trabajador.objects.filter(estatus="activo").values("tipo_personal").annotate(
        m=Count("id", filter=Q(sexo="M")),
        f=Count("id", filter=Q(sexo="F")),
        fijos=Count("id", filter=Q_FIJO),
        contr=Count("id", filter=Q_CONTRATADO)
    )
    tp_dict = {}
    for item in tp_raw:
        key = item["tipo_personal"].strip().lower() if item["tipo_personal"] else ""
        tp_dict[key] = item

    dependencias = ["barrio adentro", "gobernacion", "drsg"]
    columnas_dep = {
        "obreros": Q(tipo_personal__icontains="obrero"),
        "empleados": Q(tipo_personal__icontains="empleado"),
        "alto_nivel": Q(tipo_personal__icontains="alto nivel"),
        "fijos": Q_FIJO,
        "contratados": Q_CONTRATADO,
    }
    conteos_dep = Trabajador.objects.filter(estatus="activo").aggregate(**{
        f"d{i}_{col}": Count("id", filter=Q(dependencia__icontains=dep) & filtro)
        for i, dep in enumerate(dependencias)
        for col, filtro in columnas_dep.items()
    })
    info_deps = [
        {col: conteos_dep[f"d{i}_{col}"] for col in columnas_dep}
        for i in range(len(dependencias))
    ]

    info_fmba = info_deps[0]
    info_gob = info_deps[1]
    info_drsg = info_deps[2]

    ctx = {
        "total": totales["total"],
        "activos": totales["activos"],
        "p_activos": calc_pct(totales["activos"], t_total),
        "egresados": totales["egresados"],
        "p_egresados": calc_pct(totales["egresados"], t_total),
        "jubilados": totales["jubilados"],
        "p_jubilados": calc_pct(totales["jubilados"], t_total),
        "fallecidos": totales["fallecidos"],
        "p_fallecidos": calc_pct(totales["fallecidos"], t_total),
        "incapacitados": totales["incapacitados"],
        "p_incapacitados": calc_pct(totales["incapacitados"], t_total),
        "reposo": totales["reposo"],
        "p_reposo": calc_pct(totales["reposo"], t_total),
        "suspendidos": totales["suspendidos"],
        "p_suspendidos": calc_pct(totales["suspendidos"], t_total),

        "activos_m": eg_dict.get("activo", {}).get("m", 0),
        "activos_f": eg_dict.get("activo", {}).get("f", 0),
        "egresados_m": eg_dict.get("egresado", {}).get("m", 0),
        "egresados_f": eg_dict.get("egresado", {}).get("f", 0),
        "jubilados_m": eg_dict.get("jubilado", {}).get("m", 0),
        "jubilados_f": eg_dict.get("jubilado", {}).get("f", 0),
        "fallecidos_m": eg_dict.get("fallecido", {}).get("m", 0),
        "fallecidos_f": eg_dict.get("fallecido", {}).get("f", 0),
        "incap_m": eg_dict.get("incapacitado", {}).get("m", 0),
        "incap_f": eg_dict.get("incapacitado", {}).get("f", 0),
        "reposo_m": eg_dict.get("reposo", {}).get("m", 0),
        "reposo_f": eg_dict.get("reposo", {}).get("f", 0),
        "susp_m": eg_dict.get("suspendido", {}).get("m", 0),
        "susp_f": eg_dict.get("suspendido", {}).get("f", 0),

        "total_fijos": totales["fijos"],
        "p_fijos": calc_pct(totales["fijos"], t_activos),
        "total_contr": totales["contratados"],
        "p_contr": calc_pct(totales["contratados"], t_activos),

        "t_obreros": totales["obreros"],
        "p_obreros": calc_pct(totales["obreros"], t_activos),
        "obr_stats": tp_dict.get("obrero", {"m": 0, "f": 0, "fijos": 0, "contr": 0}),

        "t_empleados": totales["empleados"],
        "p_empleados": calc_pct(totales["empleados"], t_activos),
        "emp_stats": tp_dict.get("empleado", {"m": 0, "f": 0, "fijos": 0, "contr": 0}),

        "t_alto": totales["alto_nivel"],
        "p_alto": calc_pct(totales["alto_nivel"], t_activos),
        "alto_stats": tp_dict.get("alto nivel", {"m": 0, "f": 0, "fijos": 0, "contr": 0}),

        "chart_labels": ["Barrio Adentro", "Gobernación", "DRSG"],
        "chart_data": [totales["fmba"], totales["gob"], totales["drsg"]],

        "info_fmba": info_fmba,
        "info_gob": info_gob,
        "info_drsg": info_drsg,
    }

    guardar_cifrado(CACHE_KEY_GRAFICA, ctx, timeout=None)
    return ctx

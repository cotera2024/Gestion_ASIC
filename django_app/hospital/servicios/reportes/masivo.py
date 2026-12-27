from django.db.models import CharField, Count, F, Q, Value
from django.db.models.functions import Coalesce, Trim, TruncMonth

from hospital.cache.cifrada import guardar_cifrado, leer_cifrado
from hospital.cache.claves import CACHE_KEY_MASIVO, CACHE_TRABAJADORES_VERSION_KEY
from hospital.cache.versiones import obtener_version_cache
from hospital.models import Trabajador
from hospital.nucleo.cifrado import decrypt_value
from hospital.servicios.reportes.filtros import Q_CONTRATADO, Q_FIJO


def obtener_data_reporte_masivo(forzar_recarga=False):
    if not forzar_recarga:
        data = leer_cifrado(CACHE_KEY_MASIVO)
        if data:
            return data

    version_inicial = obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY)
    total = Trabajador.objects.count() or 1
    activos = Trabajador.objects.filter(estatus="activo")
    total_activos = activos.count() or 1

    def _procesar_grupo(campo_db, nombre_display="Sin especificar"):
        qs = activos.annotate(
            n=Coalesce(Trim(F(campo_db)), Value(nombre_display, output_field=CharField()))
        ).values("n").annotate(
            c=Count("id"), m=Count("id", filter=Q(sexo="M")), f=Count("id", filter=Q(sexo="F")),
            fijos=Count("id", filter=Q_FIJO), contr=Count("id", filter=Q_CONTRATADO)
        ).order_by("-c")
        return [{
            "nombre": item["n"],
            "cantidad": item["c"],
            "m": item["m"],
            "f": item["f"],
            "fijos": item["fijos"],
            "contratados": item["contr"],
            "pct": f"{(item['c'] / total_activos) * 100:.1f}".replace(",", "."),
            "pct_display": f"{(item['c'] / total_activos) * 100:.1f}"
        } for item in qs]

    def _procesar_direccion():
        direcciones = {}
        for t in activos.only('_direccion_encrypted'):
            direccion = decrypt_value(t._direccion_encrypted) or "Sin especificar"
            direcciones[direccion] = direcciones.get(direccion, 0) + 1
        return [{
            "nombre": k,
            "cantidad": v,
            "pct": f"{(v / total_activos) * 100:.1f}".replace(",", "."),
            "pct_display": f"{(v / total_activos) * 100:.1f}"
        } for k, v in sorted(direcciones.items(), key=lambda x: x[1], reverse=True)]

    def _distribucion_edad():
        rangos = [
            ("18-25", (18, 25)),
            ("26-35", (26, 35)),
            ("36-45", (36, 45)),
            ("46-55", (46, 55)),
            ("56-64", (56, 64)),
            ("65+", (65, 200))
        ]
        columnas = {
            "cantidad": Q(),
            "m": Q(sexo="M"),
            "f": Q(sexo="F"),
            "obreros": Q(tipo_personal="obrero"),
            "empleados": Q(tipo_personal="empleado"),
            "alto_nivel": Q(tipo_personal="alto nivel"),
        }
        conteos = activos.aggregate(**{
            f"r{i}_{col}": Count("id", filter=Q(edad__gte=min_edad, edad__lte=max_edad) & filtro)
            for i, (_, (min_edad, max_edad)) in enumerate(rangos)
            for col, filtro in columnas.items()
        })
        resultado = []
        for i, (nombre, _) in enumerate(rangos):
            cantidad = conteos[f"r{i}_cantidad"]
            if cantidad == 0:
                continue
            resultado.append({
                "rango": nombre,
                "cantidad": cantidad,
                "m": conteos[f"r{i}_m"],
                "f": conteos[f"r{i}_f"],
                "obreros": conteos[f"r{i}_obreros"],
                "empleados": conteos[f"r{i}_empleados"],
                "alto_nivel": conteos[f"r{i}_alto_nivel"],
                "pct": f"{(cantidad / total_activos) * 100:.1f}".replace(",", "."),
                "pct_display": f"{(cantidad / total_activos) * 100:.1f}"
            })
        return resultado

    def _egresos_por_mes():
        egresos_tipos = ["egresado", "jubilado", "fallecido", "incapacitado"]
        qs = Trabajador.objects.filter(estatus__in=egresos_tipos, fecha_egreso__isnull=False).annotate(
            mes=TruncMonth('fecha_egreso')
        ).values('mes', 'estatus').annotate(total=Count('id')).order_by('mes')
        agrupado = {}
        for item in qs:
            mes_str = item['mes'].strftime('%Y-%m') if item['mes'] else "S/F"
            if mes_str not in agrupado:
                agrupado[mes_str] = {"egresado": 0, "jubilado": 0, "fallecido": 0, "incapacitado": 0}
            agrupado[mes_str][item['estatus']] = item['total']
        resultado = []
        for mes, datos in sorted(agrupado.items()):
            resultado.append({
                "mes": mes,
                "egresado": datos["egresado"],
                "jubilado": datos["jubilado"],
                "fallecido": datos["fallecido"],
                "incapacitado": datos["incapacitado"]
            })
        return resultado

    contexto = {
        "total_trabajadores": total,
        "total_activos": total_activos,
        "ubicaciones_list": _procesar_grupo("ubicacion_fisica"),
        "centro_votacion_list": _procesar_grupo("centro_votacion"),
        "direccion_list": _procesar_direccion(),
        "funciones_list": _procesar_grupo("funciones__descripcion", "Sin Función"),
        "grado_list": _procesar_grupo("grado_instruccion__nombre", "Sin Grado"),
        "cargo_list": _procesar_grupo("cargo__nombre", "Sin Cargo"),
        "distribucion_edad": _distribucion_edad(),
        "egresos_por_mes": _egresos_por_mes(),
        "ingresos_por_mes": obtener_ingresos_por_mes(),
    }

    def _analizar_anios(filtro_extra, campo_fecha="fecha_ingreso"):
        qs = Trabajador.objects.filter(filtro_extra).values(f"{campo_fecha}__year").annotate(c=Count("id")).order_by(f"-{campo_fecha}__year")
        return [{"anio": str(i[f"{campo_fecha}__year"] or "S/F"), "cantidad": i["c"]} for i in qs]

    contexto.update({
        "anios_ingreso": _analizar_anios(Q(pk__gt=0), "fecha_ingreso"),
        "anios_egreso": _analizar_anios(Q(estatus="egresado"), "fecha_egreso"),
        "anios_jubilacion": _analizar_anios(Q(estatus="jubilado"), "fecha_egreso"),
        "anios_fallecidos": _analizar_anios(Q(estatus="fallecido"), "fecha_egreso"),
    })

    if obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY) == version_inicial:
        guardar_cifrado(CACHE_KEY_MASIVO, contexto, timeout=None)
    return contexto


def obtener_ingresos_por_mes():
    qs = Trabajador.objects.filter(fecha_ingreso__isnull=False).annotate(
        mes=TruncMonth('fecha_ingreso')
    ).values('mes').annotate(total=Count('id')).order_by('mes')
    return [{"mes": item['mes'].strftime('%Y-%m') if item['mes'] else "S/F", "cantidad": item['total']} for item in qs]

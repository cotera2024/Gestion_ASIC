from django.conf import settings
from django.core.paginator import Paginator
from django.template.response import TemplateResponse as render

from hospital.cache.claves import CACHE_TRABAJADORES_VERSION_KEY
from hospital.cache.etag import construir_etag, respuesta_json_etag
from hospital.cache.versiones import obtener_version_cache
from hospital.servicios.reportes.grafica import obtener_data_grafica
from hospital.servicios.reportes.masivo import obtener_data_reporte_masivo, obtener_ingresos_por_mes


def reportegrafica(request):
    contexto_grafica = obtener_data_grafica()

    data_masivo = obtener_data_reporte_masivo()

    años_set = set()
    s_ing = {}
    s_egr = {}
    s_jub = {}
    s_fal = {}

    def procesar_lista(lista, destino_dict):
        for item in lista:
            anio_raw = str(item['anio']).strip()
            if anio_raw == "S/F" or not anio_raw:
                continue

            try:
                anio_str = str(int(float(anio_raw)))
            except (ValueError, TypeError):
                continue

            años_set.add(anio_str)
            destino_dict[anio_str] = destino_dict.get(anio_str, 0) + item['cantidad']

    procesar_lista(data_masivo.get('anios_ingreso', []), s_ing)
    procesar_lista(data_masivo.get('anios_egreso', []), s_egr)
    procesar_lista(data_masivo.get('anios_jubilacion', []), s_jub)
    procesar_lista(data_masivo.get('anios_fallecidos', []), s_fal)

    años_ordenados = sorted(list(años_set), key=lambda x: int(x))

    labels_anual = años_ordenados
    ingresos_anual = [s_ing.get(a, 0) for a in años_ordenados]
    egresos_anual = [s_egr.get(a, 0) for a in años_ordenados]
    jubilados_anual = [s_jub.get(a, 0) for a in años_ordenados]
    fallecidos_anual = [s_fal.get(a, 0) for a in años_ordenados]

    ingresos_mensual_raw = data_masivo.get('ingresos_por_mes')
    if ingresos_mensual_raw is None:
        ingresos_mensual_raw = obtener_ingresos_por_mes()
    ingresos_mensual_dict = {item['mes']: item['cantidad'] for item in ingresos_mensual_raw}

    egresos_por_mes = data_masivo.get('egresos_por_mes', [])
    egresos_mensual_dict = {}
    jubilados_mensual_dict = {}
    fallecidos_mensual_dict = {}

    for item in egresos_por_mes:
        mes = item['mes']
        egresos_mensual_dict[mes] = item.get('egresado', 0)
        jubilados_mensual_dict[mes] = item.get('jubilado', 0)
        fallecidos_mensual_dict[mes] = item.get('fallecido', 0)

    todos_meses = set()
    todos_meses.update(ingresos_mensual_dict.keys())
    todos_meses.update(egresos_mensual_dict.keys())
    todos_meses.update(jubilados_mensual_dict.keys())
    todos_meses.update(fallecidos_mensual_dict.keys())
    meses_ordenados = sorted(todos_meses)

    labels_mensual = meses_ordenados
    ingresos_mensual = [ingresos_mensual_dict.get(m, 0) for m in meses_ordenados]
    egresos_mensual = [egresos_mensual_dict.get(m, 0) for m in meses_ordenados]
    jubilados_mensual = [jubilados_mensual_dict.get(m, 0) for m in meses_ordenados]
    fallecidos_mensual = [fallecidos_mensual_dict.get(m, 0) for m in meses_ordenados]

    contexto_grafica.update({
        'labels_anual': labels_anual,
        'ingresos_anual': ingresos_anual,
        'egresos_anual': egresos_anual,
        'jubilados_anual': jubilados_anual,
        'fallecidos_anual': fallecidos_anual,
        'labels_mensual': labels_mensual,
        'ingresos_mensual': ingresos_mensual,
        'egresos_mensual': egresos_mensual,
        'jubilados_mensual': jubilados_mensual,
        'fallecidos_mensual': fallecidos_mensual,
        'nominatim_user_agent': settings.NOMINATIM_USER_AGENT,
        'default_country': settings.DEFAULT_COUNTRY,
    })

    return render(request, "pc/reportes/reportes.html", contexto_grafica)


def api_reporte_scroll(request):
    tipo = (request.GET.get("tipo") or "").strip()
    page_num = (request.GET.get("page") or "1").strip()
    v_trab = obtener_version_cache(CACHE_TRABAJADORES_VERSION_KEY)
    etag = construir_etag("rep-scroll", tipo or "vacio", page_num, f"v{v_trab}")

    def _producir():
        data_masiva = obtener_data_reporte_masivo()
        mapping = {
            "ubicaciones": "ubicaciones_list",
            "centros": "centro_votacion_list",
            "direcciones": "direccion_list",
            "funciones": "funciones_list",
            "grados": "grado_list",
            "cargos": "cargo_list",
            "edades": "distribucion_edad",
            "anios_ingreso": "anios_ingreso",
            "anios_egreso": "anios_egreso",
            "anios_jub": "anios_jubilacion",
            "anios_fall": "anios_fallecidos",
        }
        key_dict = mapping.get(tipo)
        lista_completa = data_masiva.get(key_dict, [])
        paginator = Paginator(lista_completa, 25)
        page_obj = paginator.get_page(page_num)
        return {
            "data": list(page_obj.object_list),
            "has_next": page_obj.has_next(),
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
        }

    return respuesta_json_etag(request, etag, _producir)

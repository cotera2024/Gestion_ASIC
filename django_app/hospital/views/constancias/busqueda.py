from django.template.response import TemplateResponse as render

from hospital.nucleo.json_rapido import de_json
from hospital.forms.personal import BuscarTrabajadorForm
from hospital.servicios.personal.buscador import obtener_data_buscador_universal


def _resolver_sueldo_cargo(trabajador_dict):
    sueldo = trabajador_dict.get('cargo_sueldo')
    if sueldo is not None:
        try:
            val = float(sueldo)
            return format(val, '.2f') if val > 0 else "No especificado"
        except (ValueError, TypeError):
            return "No especificado"
    return "No especificado"


def _datos_busqueda(request):
    valor = (
        request.GET.get("cedula")
        or request.GET.get("cedula_codigo")
        or request.GET.get("q")
        or ""
    ).strip()
    if not valor:
        return None
    if any(ch.isdigit() for ch in valor):
        return {"cedula_codigo": valor}
    return {"nombre_apellido": valor}


def _buscar_para_constancia(request, plantilla):
    form = BuscarTrabajadorForm(_datos_busqueda(request))
    trabajadores = []

    if form.is_valid():
        cedula = form.cleaned_data.get("cedula_codigo", "").strip().lower()
        nombre = form.cleaned_data.get("nombre_apellido", "").strip().lower()

        if cedula or nombre:
            data_buscador = obtener_data_buscador_universal()
            todos = de_json(data_buscador['trabajadores_json'])
            if cedula:
                trabajadores = [t for t in todos if cedula in (t.get('cedula') or '').lower()]
            else:
                trabajadores = [
                    t for t in todos
                    if nombre in f"{t.get('nombres', '')} {t.get('apellidos', '')}".lower()
                ]

            for t in trabajadores:
                t['sueldo_cargo'] = _resolver_sueldo_cargo(t)

    return render(
        request,
        plantilla,
        {"form": form, "trabajadores": trabajadores},
    )


def planilla_trabajador(request):
    return _buscar_para_constancia(request, "pc/constancias/buscar_constancia_trabajo.html")


def buscar_trabajador_articulo(request):
    return _buscar_para_constancia(request, "pc/constancias/buscar_constancia_ubicacion.html")


def constancia_aceptacion_trabajador(request):
    return _buscar_para_constancia(request, "pc/constancias/buscar_constancia_aceptacion.html")


def vista_submenu(request):
    return render(request, "pc/constancias/menu_constancias.html")

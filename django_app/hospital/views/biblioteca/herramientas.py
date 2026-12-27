import math

from django.http import HttpResponse
from django.utils.html import escape
from django.views.decorators.http import require_POST

MAX_VALOR_CONVERSION = 1_000_000_000_000.0


@require_POST
def herramienta_num_letras(request):
    modo = str(request.POST.get("modo_conversion") or "").strip().lower()
    valor_str = str(request.POST.get("valor") or "").strip().replace(",", ".")
    if not valor_str:
        return HttpResponse('<span class="text-muted">Esperando valor...</span>')
    try:
        valor = float(valor_str)
    except ValueError:
        return HttpResponse('<span class="text-danger">Número inválido</span>')
    if not math.isfinite(valor) or abs(valor) > MAX_VALOR_CONVERSION:
        return HttpResponse('<span class="text-danger">Valor fuera de rango permitido</span>')

    if modo == "letras":
        try:
            from num2words import num2words
            formato_moneda = str(request.POST.get("formato_moneda") or "").strip().lower() in ("1", "true", "si", "on")
            if formato_moneda:
                negativo = valor < 0
                abs_val = abs(valor)
                entero = int(abs_val)
                centimos = int(round((abs_val - entero) * 100))
                if centimos == 100:
                    entero += 1
                    centimos = 0
                texto_ent = num2words(entero, lang="es")
                moneda = "bolívar" if entero == 1 else "bolívares"
                pref = "Menos " if negativo else ""
                texto_final = f"{pref}{texto_ent} {moneda} con {centimos:02d}/100".strip().capitalize()
            else:
                texto = num2words(valor, lang="es")
                texto_final = texto.capitalize()
            return HttpResponse(f'<span class="text-primary fw-bold">{escape(texto_final)}</span>')
        except Exception:
            return HttpResponse('<span class="text-danger">Error al procesar texto</span>')
    elif modo == "unidades":
        tipo = str(request.POST.get("tipo_unidad") or "").strip().lower()
        origen = str(request.POST.get("unidad_origen") or "").strip().lower()
        destino = str(request.POST.get("unidad_destino") or "").strip().lower()
        resultado = 0
        if tipo == "temperatura":
            unidades_temp = {"c", "f", "k"}
            if origen not in unidades_temp or destino not in unidades_temp:
                return HttpResponse('<span class="text-danger">Unidad de temperatura no reconocida</span>')
            celsius = valor
            if origen == "f":
                celsius = (valor - 32) * 5 / 9
            elif origen == "k":
                celsius = valor - 273.15
            if destino == "c":
                resultado = celsius
            elif destino == "f":
                resultado = (celsius * 9 / 5) + 32
            else:
                resultado = celsius + 273.15
            res_fmt = f"{resultado:.1f}"
        else:
            factores = {
                "peso": {
                    "mcg": 0.000001, "mg": 0.001, "g": 1, "kg": 1000,
                    "lb": 453.592, "oz": 28.3495, "t": 1000000,
                },
                "volumen": {
                    "ml": 1, "cc": 1, "l": 1000, "gotas": 0.05,
                    "cdita": 5, "cda": 15, "oz_fl": 29.57, "gal": 3785.41,
                },
                "distancia": {
                    "mm": 0.001, "cm": 0.01, "m": 1, "km": 1000,
                    "in": 0.0254, "ft": 0.3048, "yd": 0.9144, "mi": 1609.34,
                },
                "presion": {
                    "mmhg": 1, "kpa": 7.50062, "psi": 51.7149, "bar": 750.062, "atm": 760,
                },
                "glucosa": {
                    "mgdl": 1, "mmol": 18.0182,
                },
                "datos": {
                    "b": 0.000001, "kb": 0.001, "mb": 1, "gb": 1024, "tb": 1048576,
                },
            }
            if tipo in factores and origen in factores[tipo] and destino in factores[tipo]:
                val_base = valor * factores[tipo][origen]
                resultado = val_base / factores[tipo][destino]
                if abs(resultado) < 0.01 and resultado != 0:
                    res_fmt = f"{resultado:.6f}"
                elif resultado.is_integer():
                    res_fmt = f"{int(resultado)}"
                else:
                    res_fmt = f"{resultado:.4f}"
                res_fmt = res_fmt.rstrip("0").rstrip(".") if "." in res_fmt else res_fmt
            else:
                return HttpResponse('<span class="text-danger">Unidad no reconocida</span>')
        return HttpResponse(f'<span class="text-success fw-bold">{escape(res_fmt)} {escape(destino.upper())}</span>')
    return HttpResponse('<span class="text-danger">Modo desconocido</span>')

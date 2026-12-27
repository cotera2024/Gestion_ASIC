import re
import secrets

from django.utils.html import escape

from hospital.servicios.asistente.validacion import html_errores, validar_catalogo
from hospital.models import Cargo, Funciones, GradoInstruccion
from hospital.servicios.asistente.busqueda import _resolver_catalogo
from hospital.servicios.asistente.presentacion import _generar_reporte_confirmacion_html


def _validar_coherencia_cargo_grado_funciones(cargo_obj, grado_obj=None, funciones_obj=None):
    if not cargo_obj:
        return True, "", [], []

    grados_permitidos = list(cargo_obj.grado.values_list('nombre', flat=True)) if cargo_obj.id else []
    funciones_permitidas = list(cargo_obj.funciones.values_list('descripcion', flat=True)) if cargo_obj.id else []

    if grado_obj and cargo_obj.id and grados_permitidos:
        if not cargo_obj.grado.filter(id=grado_obj.id).exists():
            grados_str = ", ".join([f"<strong>{escape(str(g))}</strong>" for g in grados_permitidos])
            error_html = f"""
            <div style="margin-bottom:15px; padding:16px 18px; background: rgba(255, 193, 7, 0.1); border-left: 4px solid #ffc107; border-radius: 0 10px 10px 0;">
                <div style="color: #ffc107; font-weight: bold; margin-bottom: 6px;">
                    <i class="fas fa-exclamation-triangle me-1"></i> Incompatibilidad de Cargo y Grado de Instrucción
                </div>
                <div style="color: #fff; font-size: 0.95em; line-height: 1.6;">
                    El cargo <strong>{escape(cargo_obj.nombre)}</strong> no puede asignarse con el grado de instrucción <strong>{escape(grado_obj.nombre)}</strong>.<br>
                    En el catálogo institucional, este cargo requiere uno de los siguientes grados: {grados_str}.
                </div>
            </div>
            """
            return False, error_html, grados_permitidos, funciones_permitidas

    if funciones_obj and cargo_obj.id and funciones_permitidas:
        if not funciones_obj.cargo.filter(id=cargo_obj.id).exists():
            funcs_str = ", ".join([f"<strong>{escape(str(f))}</strong>" for f in funciones_permitidas[:5]])
            error_html = f"""
            <div style="margin-bottom:15px; padding:16px 18px; background: rgba(255, 193, 7, 0.1); border-left: 4px solid #ffc107; border-radius: 0 10px 10px 0;">
                <div style="color: #ffc107; font-weight: bold; margin-bottom: 6px;">
                    <i class="fas fa-exclamation-triangle me-1"></i> Función no vinculada al Cargo
                </div>
                <div style="color: #fff; font-size: 0.95em; line-height: 1.6;">
                    La función <em>'{escape(funciones_obj.descripcion)}'</em> no pertenece al cargo <strong>{escape(cargo_obj.nombre)}</strong>.<br>
                    Funciones válidas para este cargo: {funcs_str}.
                </div>
            </div>
            """
            return False, error_html, grados_permitidos, funciones_permitidas

    if cargo_obj.id and not grados_permitidos:
        error_html = f"""
        <div style="margin-bottom:15px; padding:16px 18px; background: rgba(255, 193, 7, 0.1); border-left: 4px solid #ffc107; border-radius: 0 10px 10px 0;">
            <div style="color: #ffc107; font-weight: bold; margin-bottom: 6px;">
                <i class="fas fa-exclamation-triangle me-1"></i> Advertencia: Cargo sin Grados de Instrucción Asignados
            </div>
            <div style="color: #fff; font-size: 0.95em; line-height: 1.6;">
                El cargo <strong>{escape(cargo_obj.nombre)}</strong> existe pero aún no tiene ningún grado de instrucción vinculado en el catálogo institucional.<br>
                Te sugiero registrar los grados permitidos desde la configuración del plantel.
            </div>
            <div style="margin-top: 10px;">
                <a href="/configurar-plantel/" class="btn btn-sm btn-outline-warning" style="border-radius: 16px; font-weight: 600; text-decoration: none;">
                    <i class="fas fa-sitemap me-1"></i> Asignar Grados al Cargo
                </a>
            </div>
        </div>
        """
        return False, error_html, [], funciones_permitidas

    if cargo_obj.id and not funciones_permitidas and funciones_obj:
        error_html = f"""
        <div style="margin-bottom:15px; padding:16px 18px; background: rgba(255, 193, 7, 0.1); border-left: 4px solid #ffc107; border-radius: 0 10px 10px 0;">
            <div style="color: #ffc107; font-weight: bold; margin-bottom: 6px;">
                <i class="fas fa-exclamation-triangle me-1"></i> Cargo sin Funciones Laborales Asignadas
            </div>
            <div style="color: #fff; font-size: 0.95em; line-height: 1.6;">
                El cargo <strong>{escape(cargo_obj.nombre)}</strong> no posee funciones laborales específicas registradas en el sistema.<br>
                Te sugiero registrar las funciones asignadas a este cargo.
            </div>
            <div style="margin-top: 10px;">
                <a href="/configurar-plantel/" class="btn btn-sm btn-outline-warning" style="border-radius: 16px; font-weight: 600; text-decoration: none;">
                    <i class="fas fa-tasks me-1"></i> Registrar Funciones para este Cargo
                </a>
            </div>
        </div>
        """
        return False, error_html, grados_permitidos, []

    return True, "", grados_permitidos, funciones_permitidas


def _errores_catalogo(staged_action):
    entidad = (staged_action.get("entidad") or "").lower().strip()
    operacion = (staged_action.get("operacion") or "crear").lower().strip()
    datos = staged_action.get("datos_catalogo") or {}
    identificador = staged_action.get("identificador")

    if entidad in ("cargo", "cargos"):
        base = datos.get("nombre") or identificador or ""
        nombre = datos.get("nuevo_nombre") or base
        instancia = _resolver_catalogo(Cargo, base) if operacion != "crear" else None
        grado = _resolver_catalogo(GradoInstruccion, datos.get("grado")) if datos.get("grado") else None
        relacionados = list(instancia.grado.values_list("id", flat=True)) if instancia else []
        if grado:
            relacionados.append(grado.id)
    elif entidad in ("grado", "grados", "grado_instruccion"):
        base = datos.get("nombre") or identificador or ""
        nombre = datos.get("nuevo_nombre") or base
        instancia = _resolver_catalogo(GradoInstruccion, base) if operacion != "crear" else None
        relacionados = []
    else:
        base = datos.get("descripcion") or datos.get("nombre") or identificador or ""
        nombre = datos.get("nueva_descripcion") or datos.get("nuevo_nombre") or base
        instancia = _resolver_catalogo(Funciones, base, campo_nombre="descripcion") if operacion != "crear" else None
        cargo = _resolver_catalogo(Cargo, datos.get("cargo")) if datos.get("cargo") else None
        relacionados = list(instancia.cargo.values_list("id", flat=True)) if instancia else []
        if cargo:
            relacionados.append(cargo.id)
    if entidad not in ("funcion", "funciones"):
        nombre = str(nombre).strip().title()
    return validar_catalogo(entidad, nombre, relacionados, instancia=instancia)


def _validar_y_preparar_borrador_catalogo(staged_action, pregunta=""):
    entidad = (staged_action.get("entidad") or "").lower().strip()
    operacion = (staged_action.get("operacion") or "crear").lower().strip()
    datos = staged_action.setdefault("datos_catalogo", staged_action.get("datos", {}))

    p_low = (pregunta or "").lower()
    if not entidad:
        if "cargo" in p_low:
            entidad = "cargo"
        elif "grado" in p_low:
            entidad = "grado"
        elif "funcion" in p_low or "funciones" in p_low:
            entidad = "funcion"
        else:
            return False, ["entidad_desconocida"], "Indica si deseas crear o editar un Cargo, un Grado de Instrucción o una Función."
        staged_action["entidad"] = entidad

    detalles_mostrar = {
        "Tipo de Catálogo": entidad.capitalize(),
        "Operación Solicitada": "Nuevo Registro" if operacion == "crear" else "Modificación / Edición",
    }

    if entidad in ["cargo", "cargos"]:
        nom = datos.get("nombre") or datos.get("nuevo_nombre") or staged_action.get("identificador")
        if not nom and pregunta:
            m_nom = re.search(r'(?:cargo)\s+([a-zA-ZáéíóúÁÉÍÓÚñÑ\s]+?)(?:\s+con|\s+sueldo|\s+grado|$)', p_low)
            if m_nom:
                nom = m_nom.group(1).strip()
        if not nom:
            staged_action["estado"] = "recopilando"
            return False, ["nombre_cargo"], "¿Cuál es el nombre del cargo que deseas crear o modificar?"

        datos["nombre"] = nom.title()
        detalles_mostrar["Nombre del Cargo"] = nom.title()

        if not datos.get("grado"):
            for g_db in GradoInstruccion.objects.all():
                if re.search(r'\b' + re.escape(g_db.nombre.lower()) + r'\b', p_low):
                    datos["grado"] = g_db.nombre
                    break

        if operacion == "crear" and not datos.get("grado"):
            grados_disp = list(GradoInstruccion.objects.all())
            if grados_disp:
                staged_action["estado"] = "recopilando"
                lista_g = ", ".join([f"<strong>{escape(g.nombre)}</strong>" for g in grados_disp])
                card_g = f"""
                <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px; box-shadow: 0 4px 20px rgba(0, 229, 255, 0.15);">
                    <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                        <i class="fas fa-graduation-cap me-2"></i> Grado Requerido para el Cargo
                    </div>
                    <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 6px;">
                        Cargo a registrar: <strong style="color: #fff; font-size: 1.05em;">{escape(nom.title())}</strong>.
                    </div>
                    <div style="color: #fff; font-size: 0.98em; margin-bottom: 10px;">
                        Para mantener la coherencia institucional, ¿qué <strong>Grado de Instrucción</strong> requiere este cargo?
                    </div>
                    <div style="background: rgba(0,0,0,0.3); border: 1px dashed rgba(0,229,255,0.4); border-radius: 8px; padding: 10px 14px; font-size: 0.92em; color: #b2ebf2;">
                        Grados disponibles en el sistema: {lista_g}.
                    </div>
                </div>
                """
                return False, ["grado_requerido"], card_g

        if datos.get("sueldo"):
            detalles_mostrar["Sueldo Asignado"] = f"{datos.get('sueldo')} Bs."
        if datos.get("grado"):
            detalles_mostrar["Grado Requerido"] = datos.get("grado")

    elif entidad in ["grado", "grados", "grado_instruccion"]:
        nom = datos.get("nombre") or datos.get("nuevo_nombre") or staged_action.get("identificador")
        if not nom and pregunta:
            m_nom = re.search(r'(?:grado)\s+([a-zA-ZáéíóúÁÉÍÓÚñÑ\s]+)', p_low)
            if m_nom:
                nom = m_nom.group(1).strip()
        if not nom:
            return False, ["nombre_grado"], "¿Cuál es el nombre del Grado de Instrucción que deseas crear o modificar?"
        detalles_mostrar["Nombre del Grado"] = nom.title()

    elif entidad in ["funcion", "funciones"]:
        desc = datos.get("descripcion") or datos.get("nombre") or staged_action.get("identificador")
        if not desc:
            return False, ["descripcion_funcion"], "¿Cuál es la descripción de la función que deseas crear o modificar?"
        detalles_mostrar["Descripción de Función"] = desc
        if datos.get("cargo"):
            detalles_mostrar["Cargo Asociado"] = datos.get("cargo")

    errores_cat = _errores_catalogo(staged_action)
    if errores_cat:
        staged_action["estado"] = "recopilando"
        staged_action.pop("token", None)
        return False, list(errores_cat), html_errores(errores_cat)

    staged_action["detalles_catalogo"] = detalles_mostrar
    staged_action["estado"] = "pendiente_confirmacion"
    staged_action["token"] = secrets.token_urlsafe(16)
    html_card = _generar_reporte_confirmacion_html(staged_action)
    return True, [], html_card

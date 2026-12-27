import logging
from decimal import Decimal
import traceback

from django.db import transaction
from django.utils.html import escape

from hospital.servicios.asistente.validacion import html_errores
from hospital.models import Cargo, Funciones, GradoInstruccion
from hospital.servicios.seguridad.bitacora import registrar_evento_seguridad
from hospital.servicios.seguridad.constantes import MOD_SISTEMA, SEV_INFO
from hospital.servicios.asistente.borradores.catalogo import _errores_catalogo
from hospital.servicios.asistente.busqueda import _resolver_catalogo
from hospital.servicios.personal.listados import invalidar_todos_los_listados

logger = logging.getLogger(__name__)


def _gestionar_catalogo(ip, request, staged_action, user):
    if not (user.is_superuser or user.groups.filter(name='ADMIN').exists()):
        return "<div style='color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;'><i class='fas fa-lock me-2'></i> Privilegios insuficientes: Solo los administradores principales pueden modificar el catálogo institucional (cargos, grados y funciones).</div>"
    entidad = (staged_action.get("entidad") or "").lower().strip()
    operacion = (staged_action.get("operacion") or "crear").lower().strip()
    datos = staged_action.get("datos_catalogo", {})
    errores_cat = _errores_catalogo(staged_action)
    if errores_cat:
        return html_errores(errores_cat)
    try:
        with transaction.atomic():
            msg_exito = ""
            if entidad in ["cargo", "cargos"]:
                nom = (datos.get("nombre") or datos.get("nuevo_nombre") or staged_action.get("identificador") or "").strip()
                sueldo = datos.get("sueldo")
                grado_str = datos.get("grado")
                if operacion == "crear":
                    if not nom:
                        return "<div style='color:#ff4d4d;'>Error: El nombre del cargo no puede estar vacío.</div>"
                    cargo_obj, created = Cargo.objects.get_or_create(nombre=nom.title())
                    if sueldo is not None and str(sueldo).strip():
                        try:
                            cargo_obj.sueldo = Decimal(str(sueldo).replace(',', '.'))
                            cargo_obj.save()
                        except Exception:
                            pass
                    if grado_str:
                        gr_obj = _resolver_catalogo(GradoInstruccion, grado_str)
                        if gr_obj:
                            cargo_obj.grado.add(gr_obj)
                    msg_exito = f"Se ha registrado exitosamente el cargo <strong>{escape(cargo_obj.nombre)}</strong> en el catálogo institucional."
                else:
                    ident = staged_action.get("identificador") or nom
                    cargo_obj = _resolver_catalogo(Cargo, ident)
                    if not cargo_obj:
                        return f"<div style='color:#ff4d4d;'>Error: No se localizó el cargo '{escape(ident)}' para editar.</div>"
                    ant_nom = cargo_obj.nombre
                    if datos.get("nuevo_nombre"):
                        cargo_obj.nombre = datos.get("nuevo_nombre").strip().title()
                    if sueldo is not None and str(sueldo).strip():
                        try:
                            cargo_obj.sueldo = Decimal(str(sueldo).replace(',', '.'))
                        except Exception:
                            pass
                    if grado_str:
                        gr_obj = _resolver_catalogo(GradoInstruccion, grado_str)
                        if gr_obj:
                            cargo_obj.grado.add(gr_obj)
                    cargo_obj.save()
                    msg_exito = f"Se ha modificado exitosamente el cargo <strong>{escape(cargo_obj.nombre)}</strong> (anterior: {escape(ant_nom)})."

            elif entidad in ["grado", "grados", "grado_instruccion"]:
                nom = (datos.get("nombre") or datos.get("nuevo_nombre") or staged_action.get("identificador") or "").strip()
                if operacion == "crear":
                    if not nom:
                        return "<div style='color:#ff4d4d;'>Error: El nombre del grado no puede estar vacío.</div>"
                    grado_obj, created = GradoInstruccion.objects.get_or_create(nombre=nom.title())
                    msg_exito = f"Se ha registrado el grado de instrucción <strong>{escape(grado_obj.nombre)}</strong> en el catálogo."
                else:
                    ident = staged_action.get("identificador") or nom
                    grado_obj = _resolver_catalogo(GradoInstruccion, ident)
                    if not grado_obj:
                        return f"<div style='color:#ff4d4d;'>Error: No se localizó el grado '{escape(ident)}' para editar.</div>"
                    ant_nom = grado_obj.nombre
                    if datos.get("nuevo_nombre"):
                        grado_obj.nombre = datos.get("nuevo_nombre").strip().title()
                        grado_obj.save()
                    msg_exito = f"Se ha modificado el grado de instrucción a <strong>{escape(grado_obj.nombre)}</strong> (anterior: {escape(ant_nom)})."

            elif entidad in ["funcion", "funciones"]:
                desc = (datos.get("descripcion") or datos.get("nombre") or datos.get("nueva_descripcion") or staged_action.get("identificador") or "").strip()
                cargo_asoc = datos.get("cargo")
                if operacion == "crear":
                    if not desc:
                        return "<div style='color:#ff4d4d;'>Error: La descripción de la función no puede estar vacía.</div>"
                    func_obj, created = Funciones.objects.get_or_create(descripcion=desc)
                    if cargo_asoc:
                        c_obj = _resolver_catalogo(Cargo, cargo_asoc)
                        if c_obj:
                            func_obj.cargo.add(c_obj)
                    msg_exito = f"Se ha registrado la función <strong>{escape(func_obj.descripcion)}</strong> en el catálogo institucional."
                else:
                    ident = staged_action.get("identificador") or desc
                    func_obj = _resolver_catalogo(Funciones, ident, campo_nombre="descripcion")
                    if not func_obj:
                        return f"<div style='color:#ff4d4d;'>Error: No se localizó la función '{escape(ident)}' para editar.</div>"
                    ant_desc = func_obj.descripcion
                    if datos.get("nueva_descripcion") or datos.get("nuevo_nombre"):
                        func_obj.descripcion = (datos.get("nueva_descripcion") or datos.get("nuevo_nombre")).strip()
                    if cargo_asoc:
                        c_obj = _resolver_catalogo(Cargo, cargo_asoc)
                        if c_obj:
                            func_obj.cargo.add(c_obj)
                    func_obj.save()
                    msg_exito = f"Se ha modificado la función a <strong>{escape(func_obj.descripcion)}</strong> (anterior: {escape(ant_desc)})."
            else:
                return f"<div style='color:#ff4d4d;'>Entidad de catálogo '{escape(entidad)}' no reconocida.</div>"

        try:
            registrar_evento_seguridad(
                request=request,
                modulo=MOD_SISTEMA,
                severidad=SEV_INFO,
                accion=f"{operacion.upper()}_{entidad.upper()}_IA",
                descripcion=f"El Asistente IA procesó {operacion} para {entidad} en el catálogo institucional tras confirmación.",
                usuario=user if user.is_authenticated else None,
                ip=ip,
                detalles={"entidad": entidad, "operacion": operacion, "datos": datos}
            )
        except Exception as e_log:
            logger.error("Error registrando auditoría catálogo: %s", e_log)

        try:
            invalidar_todos_los_listados()
        except Exception as e_c:
            logger.error("Error invalidando caché: %s", e_c)

        if hasattr(request, 'session') and 'ia_staged_action' in request.session:
            del request.session['ia_staged_action']

        if hasattr(request, 'session'):
            hist_actual = request.session.get('ia_chat_history', [])
            hist_actual.append({
                "usuario": f"{operacion.capitalize()} {entidad}",
                "asistente": f"Operación completada en catálogo: {msg_exito}"
            })
            request.session['ia_chat_history'] = hist_actual[-6:]
            if hasattr(request.session, 'modified'):
                request.session.modified = True

        return f"""
                <div style="margin-bottom:20px; padding:22px; background: rgba(40, 167, 69, 0.12); border-left: 5px solid #28a745; border-radius: 0 16px 16px 0; box-shadow: 0 8px 25px rgba(0,0,0,0.3);">
                    <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; flex-wrap: wrap; gap: 10px;">
                        <div style="color: #28a745; font-weight: 700; font-size: 1.25em;">
                            <i class="fas fa-check-circle me-2"></i> ¡Catálogo Institucional Actualizado con Éxito!
                        </div>
                        <span style="background: rgba(40, 167, 69, 0.25); color: #81c784; padding: 4px 14px; border-radius: 20px; font-size: 0.85em; font-weight: bold; border: 1px solid #28a745;">
                            {escape(entidad.upper())} &bull; {escape(operacion.upper())}
                        </span>
                    </div>
                    <div style="color: #e8f5e9; font-size: 1.05em; line-height: 1.8; margin-bottom: 16px;">
                        {msg_exito}<br>
                        <small style="color: #a5d6a7;"><i class="fas fa-check me-1"></i> El plantel, las planillas y el buscador universal han sido sincronizados.</small>
                    </div>
                    <div style="display: flex; gap: 10px; flex-wrap: wrap; margin-top: 14px; border-top: 1px solid rgba(255,255,255,0.1); padding-top: 14px;">
                        <a href="/configurar-plantel/" class="btn btn-sm btn-info" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                            <i class="fas fa-cogs me-1"></i> Configuración de Plantel
                        </a>
                        <a href="/buscar/" class="btn btn-sm btn-outline-light" style="font-weight: 600; border-radius: 20px; padding: 6px 16px; text-decoration: none;">
                            <i class="fas fa-search me-1"></i> Ir al Buscador
                        </a>
                    </div>
                </div>
                """
    except Exception as e_tx:
        traceback.print_exc()
        return f"<div style='color:#ff4d4d;'><i class='fas fa-exclamation-triangle'></i> Error al guardar en el catálogo: {escape(str(e_tx))}</div>"

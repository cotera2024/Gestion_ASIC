import re
import secrets

from django.utils.html import escape

from hospital.servicios.asistente.validacion import html_errores, validar_noticia
from hospital.servicios.asistente.presentacion import _generar_reporte_confirmacion_html
from hospital.servicios.asistente.texto import (
    _es_frase_generica_noticia,
    _extraer_nlp_parametro,
    _limpiar_prefijo_conversacional,
)


def _preparar_borrador_noticia(staged_action, pregunta="", datos_llm=None):
    staged_action["tipo_accion"] = "publicar_noticia"
    datos = staged_action.setdefault("datos_recolectados", {})

    if datos_llm and isinstance(datos_llm, dict):
        if datos_llm.get("titulo") and not datos.get("titulo"):
            cand_t = str(datos_llm["titulo"]).strip()
            if not _es_frase_generica_noticia(cand_t, pregunta):
                datos["titulo"] = cand_t
        if datos_llm.get("contenido") and not datos.get("contenido"):
            cand_c = str(datos_llm["contenido"]).strip()
            if not _es_frase_generica_noticia(cand_c, pregunta):
                datos["contenido"] = cand_c

    titulo = (datos.get("titulo") or "").strip()
    contenido = (datos.get("contenido") or "").strip()
    paso_actual = datos.get("paso_actual", "titulo")

    preg_clean = pregunta.strip()
    preg_lower = preg_clean.lower()
    patron_noticia = re.compile(
        r'\b(?:crear|crea|creemos|publicar|publica|publiquemos|redactar|redacta|redactemos|registrar|registra|registremos|nueva|nuevo|difundir|ayuda|ayudame|ayúdame|quiero)\b.{0,35}\b(?:noticia|noticias|comunicado|comunicados|aviso|avisos)\b|'
        r'\b(?:noticia|noticias|comunicado|comunicados|aviso|avisos)\b.{0,35}\b(?:crear|crea|creemos|publicar|publica|publiquemos|redactar|redacta|redactemos|registrar|registra|registremos|nueva|nuevo|difundir|ayuda|ayudame|ayúdame|quiero)\b',
        re.IGNORECASE
    )
    es_orden_inicio = bool(patron_noticia.search(preg_lower))

    if es_orden_inicio:
        for k in ["titulo", "contenido"]:
            datos.pop(k, None)
        titulo = ""
        contenido = ""
        paso_actual = "titulo"
        datos["paso_actual"] = "titulo"

    cand_tit_nlp = _extraer_nlp_parametro(preg_clean, ["t[ií]tulo", "titulad[oa]", "con el t[ií]tulo", "de t[ií]tulo"], stop_words=["contenido", "cuerpo", "mensaje", "texto", "dice"])
    if cand_tit_nlp and not titulo:
        if not _es_frase_generica_noticia(cand_tit_nlp, pregunta):
            titulo = cand_tit_nlp.strip().capitalize()
            datos["titulo"] = titulo

    cand_cont_nlp = _extraer_nlp_parametro(preg_clean, ["contenido", "cuerpo", "mensaje", "texto", "dice"], es_bloque_texto=True)
    if cand_cont_nlp and not contenido:
        if not _es_frase_generica_noticia(cand_cont_nlp, pregunta):
            contenido = cand_cont_nlp.strip()
            datos["contenido"] = contenido

    if not titulo:
        if preg_clean and not es_orden_inicio and paso_actual == "titulo":
            cand_t = _limpiar_prefijo_conversacional(preg_clean, ["t[ií]tulo", "titulad[oa]", "titula", "con el t[ií]tulo", "de t[ií]tulo", "es"])
            if len(cand_t) >= 4 and not _es_frase_generica_noticia(cand_t, pregunta):
                titulo = cand_t.capitalize()
                datos["titulo"] = titulo
                paso_actual = "contenido"
                datos["paso_actual"] = "contenido"
            else:
                msg_err = """
                <div style="background: rgba(25,10,15,0.92); border: 1px solid #ff5252; border-radius: 12px; padding: 14px; margin-bottom: 12px;">
                    <div style="color: #ff5252; font-weight: bold; margin-bottom: 6px;">
                        <i class="fas fa-exclamation-triangle me-1"></i> Título muy corto
                    </div>
                    <div style="color: #ffebee; font-size: 0.95em;">
                        El título de la noticia debe tener al menos 4 caracteres. Por favor indica el título.
                    </div>
                </div>
                """
                staged_action["estado"] = "recopilando"
                datos["paso_actual"] = "titulo"
                return False, ["titulo_corto"], msg_err
        else:
            staged_action["estado"] = "recopilando"
            datos["paso_actual"] = "titulo"
            card_p1 = """
            <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px; box-shadow: 0 4px 20px rgba(0, 229, 255, 0.15);">
                <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                    <i class="fas fa-newspaper me-2"></i> Portal Institucional &bull; Publicar Noticia (Paso 1 de 2)
                </div>
                <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 10px;">
                    Para redactar y publicar una noticia o comunicado oficial en el portal, por favor indícame primero:
                </div>
                <div style="color: #fff; font-weight: 600; font-size: 1.02em;">
                    ¿Cuál será el <strong>Título</strong> de la noticia?
                </div>
            </div>
            """
            return False, ["titulo"], card_p1

    if not contenido:
        if preg_clean and not es_orden_inicio and paso_actual == "contenido":
            cand_c = _limpiar_prefijo_conversacional(preg_clean, ["contenido", "cuerpo", "texto", "dice", "mensaje", "de contenido", "es"])
            if len(cand_c) >= 10:
                contenido = cand_c
                datos["contenido"] = contenido
            else:
                msg_err = """
                <div style="background: rgba(25,10,15,0.92); border: 1px solid #ff5252; border-radius: 12px; padding: 14px; margin-bottom: 12px;">
                    <div style="color: #ff5252; font-weight: bold; margin-bottom: 6px;">
                        <i class="fas fa-exclamation-triangle me-1"></i> Contenido muy breve
                    </div>
                    <div style="color: #ffebee; font-size: 0.95em;">
                        El cuerpo de la noticia debe ser descriptivo (al menos 10 caracteres). Por favor redacta el mensaje a comunicar.
                    </div>
                </div>
                """
                staged_action["estado"] = "recopilando"
                datos["paso_actual"] = "contenido"
                return False, ["contenido_corto"], msg_err
        else:
            staged_action["estado"] = "recopilando"
            datos["paso_actual"] = "contenido"
            card_p2 = f"""
            <div style="background: rgba(20, 30, 48, 0.92); border: 1px solid var(--neon-cyan, #00e5ff); border-radius: 12px; padding: 18px; margin-bottom: 12px; box-shadow: 0 4px 20px rgba(0, 229, 255, 0.15);">
                <div style="color: var(--neon-cyan, #00e5ff); font-weight: bold; font-size: 1.05em; margin-bottom: 8px;">
                    <i class="fas fa-edit me-2"></i> Portal Institucional &bull; Publicar Noticia (Paso 2 de 2)
                </div>
                <div style="color: #e0f7fa; font-size: 0.98em; line-height: 1.6; margin-bottom: 6px;">
                    Título registrado: <strong style="color: #fff; font-size: 1.05em;">{escape(titulo)}</strong>.
                </div>
                <div style="color: #fff; font-size: 0.98em; margin-bottom: 8px;">
                    ¿Cuál es el <strong>Contenido o redacción</strong> detallada que deseas publicar en el comunicado?
                </div>
            </div>
            """
            return False, ["contenido"], card_p2

    _, errores_not = validar_noticia(titulo, contenido)
    if errores_not:
        for campo in errores_not:
            datos.pop(campo, None)
        staged_action["estado"] = "recopilando"
        staged_action.pop("token", None)
        return False, list(errores_not), html_errores(errores_not)

    staged_action["datos_recolectados"] = {
        "titulo": titulo,
        "contenido": contenido,
        "activo": True
    }
    staged_action["estado"] = "pendiente_confirmacion"
    staged_action["token"] = secrets.token_urlsafe(16)
    html_card = _generar_reporte_confirmacion_html(staged_action)
    return True, [], html_card

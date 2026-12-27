(function () {
    "use strict";

    if (window.__asicModalAvisosCargado) return;
    window.__asicModalAvisosCargado = true;

    const cola = [];
    let dialogo = null;
    let abierto = false;

    const CONFIG_TIPO = {
        error: { titulo: "Error", icono: "fas fa-times-circle" },
        warning: { titulo: "Atención", icono: "fas fa-exclamation-triangle" },
        success: { titulo: "Listo", icono: "fas fa-check-circle" },
        info: { titulo: "Aviso", icono: "fas fa-info-circle" },
    };

    function detectarTipo(texto) {
        const t = texto.toLowerCase();
        if (/(error|fallo|falló|no se pudo|inválid|exceder|supera el límite|no soportado)/.test(t)) {
            return "error";
        }
        if (/(exitosamente|guardado|copiado|renombrado|correctamente)/.test(t)) {
            return "success";
        }
        if (/(⚠️|falta|debe |requerido|corrige|selecciona|seleccione|no hay |no se encontr|sin archivos)/.test(t)) {
            return "warning";
        }
        return "info";
    }

    function asegurarDialogo() {
        if (dialogo && document.body.contains(dialogo)) return dialogo;

        dialogo = document.createElement("dialog");
        dialogo.className = "asic-aviso-modal";
        dialogo.setAttribute("aria-modal", "true");
        dialogo.innerHTML =
            '<div class="asic-aviso-cabecera">' +
                '<span class="asic-aviso-icono" aria-hidden="true"><i class="fas fa-info-circle"></i></span>' +
                '<h5 class="asic-aviso-titulo">Aviso</h5>' +
            "</div>" +
            '<div class="asic-aviso-cuerpo"></div>' +
            '<div class="asic-aviso-pie">' +
                '<button type="button" class="asic-aviso-btn">Aceptar</button>' +
            "</div>";

        const btn = dialogo.querySelector(".asic-aviso-btn");
        btn.addEventListener("click", function () {
            dialogo.close();
        });

        dialogo.addEventListener("click", function (e) {
            if (e.target === dialogo) dialogo.close();
        });

        dialogo.addEventListener("close", function () {
            abierto = false;
            mostrarSiguiente();
        });

        document.body.appendChild(dialogo);
        return dialogo;
    }

    function mostrarSiguiente() {
        if (abierto || cola.length === 0) return;
        if (!document.body) {
            document.addEventListener("DOMContentLoaded", mostrarSiguiente, { once: true });
            return;
        }

        const item = cola.shift();
        const el = asegurarDialogo();
        const cfg = CONFIG_TIPO[item.tipo] || CONFIG_TIPO.info;

        el.setAttribute("data-tipo", item.tipo);
        el.querySelector(".asic-aviso-icono i").className = cfg.icono;
        el.querySelector(".asic-aviso-titulo").textContent = item.titulo || cfg.titulo;
        el.querySelector(".asic-aviso-cuerpo").textContent = item.mensaje;

        abierto = true;
        if (typeof el.showModal === "function") {
            el.showModal();
        } else {
            el.setAttribute("open", "");
        }
        el.querySelector(".asic-aviso-btn").focus();
    }

    window.mostrarAvisoModal = function (mensaje, opciones) {
        const textoRaw = mensaje == null ? "" : String(mensaje);
        const tipo = (opciones && opciones.tipo) || detectarTipo(textoRaw);
        const textoLimpio = textoRaw.replace(/^\s*⚠️\s*/, "").trim();
        cola.push({
            mensaje: textoLimpio,
            tipo: tipo,
            titulo: opciones && opciones.titulo,
        });
        mostrarSiguiente();
    };

    window.alert = function (mensaje) {
        window.mostrarAvisoModal(mensaje);
    };
})();

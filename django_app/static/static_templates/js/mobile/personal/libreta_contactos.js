const escaparHtml = texto => $("<div>").text(texto == null ? "" : texto).html().replace(/"/g, "&quot;");

const textoContacto = c => [ c.nombres, c.apellidos, c.cedula, c.tipo_personal, c.dependencia, c.ubicacion_fisica ].join(" ");

const tarjetaContacto = c => {
    const nombre = escaparHtml(`${c.nombres} ${c.apellidos}`);
    const tel = c.telefono && c.telefono !== "-" ? escaparHtml(c.telefono) : "";
    const tipo = String(c.tipo_personal || "").toLowerCase().replace(/(^|\s)\S/g, l => l.toUpperCase());
    const tieneCorreo = c.correo && c.correo !== "-" && c.correo.includes("@");
    const telefonos = tel ? `\n        <a href="tel:${tel}" class="btn-action-circle btn-call" title="Llamar"><i class="fas fa-phone-alt"></i></a>\n        <a href="sms:${tel}" class="btn-action-circle btn-sms" title="SMS"><i class="fas fa-comment-dots"></i></a>\n        <a href="#" class="btn-action-circle btn-wa js-wa" data-phone="${tel}" title="WhatsApp"><i class="fab fa-whatsapp"></i></a>\n        <a href="#" class="btn-action-circle btn-tg js-tg" data-phone="${tel}" title="Telegram"><i class="fab fa-telegram-plane"></i></a>` : `\n        <div class="btn-action-circle btn-disabled" title="Sin teléfono"><i class="fas fa-phone-slash"></i></div>\n        <div class="btn-action-circle btn-disabled" title="Sin teléfono"><i class="fas fa-comment-slash"></i></div>\n        <div class="btn-action-circle btn-disabled" title="Sin teléfono"><i class="fab fa-whatsapp"></i></div>\n        <div class="btn-action-circle btn-disabled" title="Sin teléfono"><i class="fab fa-telegram-plane"></i></div>`;
    const correo = tieneCorreo ? `<a href="${window.ASIC_DATOS.url_correo.replace("/0/", `/${c.id}/`)}" class="btn-action-circle btn-mail" title="Redactar Correo"><i class="fas fa-envelope"></i></a>` : '<div class="btn-action-circle btn-disabled" title="Sin correo registrado"><i class="fas fa-envelope"></i></div>';
    return `\n        <div class="card-header-mobile">\n            <div class="avatar js-avatar" data-name="${nombre}"></div>\n            <div class="info-mobile">\n                <h3 title="${nombre}">${nombre}</h3>\n                <p><i class="fas fa-id-card"></i> <span>${escaparHtml(c.cedula)} | ${escaparHtml(tipo)}</span></p>\n                <p><i class="fas fa-building"></i> <span>${escaparHtml(c.dependencia)} (${escaparHtml(c.ubicacion_fisica)})</span></p>\n            </div>\n            <button class="btn-vcard js-vcard" data-id="${c.id}" title="Guardar contacto"><i class="fas fa-user-plus"></i></button>\n        </div>\n        <div class="actions-grid">${telefonos}${correo}</div>\n        <button class="btn-maps-unified mt-3 js-mapas" data-id="${c.id}"><i class="fas fa-map-marked-alt"></i> Ver Ubicaciones en Maps</button>`;
};

document.addEventListener("DOMContentLoaded", () => {
    const tableHeight = window.innerHeight - 230;
    const contactos = JSON.parse(document.getElementById("contactos-datos").textContent);
    const tablaContactos = $("#contactosTable").DataTable({
        data: contactos,
        columns: [ {
            data: null,
            render: (c, tipo) => tipo === "display" ? tarjetaContacto(c) : textoContacto(c)
        } ],
        deferRender: true,
        autoWidth: false,
        scrollY: tableHeight + "px",
        scrollCollapse: true,
        scroller: {
            displayBuffer: 4
        },
        ordering: false,
        dom: "t",
        language: {
            emptyTable: "Sin registros."
        }
    });
    const contactoDe = boton => contactos.find(c => c.id === Number(boton.dataset.id));
    $("#contactosTable").on("click", ".js-vcard", function() {
        const c = contactoDe(this);
        descargarVCard(`${c.nombres} ${c.apellidos}`, c.telefono, c.dependencia, c.cargo_nombre === "-" ? "Personal" : c.cargo_nombre);
    }).on("click", ".js-mapas", function() {
        const c = contactoDe(this);
        if (!c) return;
        if (c.direccion !== undefined || c.centro_votacion !== undefined) {
            abrirModalMapas(c.direccion, c.centro_votacion);
            return;
        }
        const $btn = $(this);
        const htmlPrevio = $btn.html();
        $btn.prop("disabled", true).html('<i class="fas fa-spinner fa-spin"></i> Cargando ubicación...');
        const consultar = reintentos => {
            const ctrl = typeof AbortController !== "undefined" ? new AbortController : null;
            const timer = ctrl ? setTimeout(() => ctrl.abort(), 6e3) : null;
            return fetch(`/api/trabajadores/detalle/${encodeURIComponent(c.id)}/`, {
                credentials: "same-origin",
                headers: {
                    "X-Requested-With": "XMLHttpRequest"
                },
                signal: ctrl ? ctrl.signal : undefined
            }).then(r => {
                if (timer) clearTimeout(timer);
                if (!r.ok) throw new Error("HTTP " + r.status);
                return r.json();
            }).catch(err => {
                if (timer) clearTimeout(timer);
                if (reintentos > 0) {
                    return new Promise(res => setTimeout(res, 500)).then(() => consultar(reintentos - 1));
                }
                throw err;
            });
        };
        consultar(1).then(det => {
            c.direccion = det ? det.direccion || "" : "";
            c.centro_votacion = det ? det.centro_votacion || "" : "";
            abrirModalMapas(c.direccion, c.centro_votacion);
        }).catch(() => abrirModalMapas("", "")).finally(() => $btn.prop("disabled", false).html(htmlPrevio));
    });
    let debounceContactos = null;
    $("#customSearch").off("keyup input").on("input", function() {
        const valor = this.value;
        clearTimeout(debounceContactos);
        debounceContactos = setTimeout(() => {
            tablaContactos.search(valor).draw();
        }, 180);
    });
    const colors = [ "#0056b3", "#28a745", "#dc3545", "#fd7e14", "#6f42c1", "#20c997", "#e83e8c" ];
    const actualizarAvatares = () => {
        document.querySelectorAll(".js-avatar:not(.procesado)").forEach(avatar => {
            const name = avatar.getAttribute("data-name").trim();
            const parts = name.split(" ").filter(p => p.length > 0);
            let initials = parts.length >= 2 ? parts[0][0] + parts[1][0] : parts[0].substring(0, 2);
            avatar.textContent = initials.toUpperCase();
            const charCodeSum = name.split("").reduce((acc, char) => acc + char.charCodeAt(0), 0);
            avatar.style.backgroundColor = colors[charCodeSum % colors.length];
            avatar.classList.add("procesado");
        });
    };
    tablaContactos.on("draw.dt", actualizarAvatares);
    actualizarAvatares();
    const formatVZPhone = phone => {
        if (!phone || phone === "-" || phone === "None") return null;
        let clean = phone.replace(/\D/g, "");
        if (clean.startsWith("0") && clean.length === 11) return "58" + clean.substring(1);
        if (clean.length === 10) return "58" + clean;
        return clean;
    };
    const configurarRedes = () => {
        document.querySelectorAll(".js-wa:not(.ready)").forEach(btn => {
            const formated = formatVZPhone(btn.getAttribute("data-phone"));
            if (formated) {
                btn.href = `https://wa.me/${formated}`;
                btn.classList.add("ready");
            }
        });
        document.querySelectorAll(".js-tg:not(.ready)").forEach(btn => {
            const formated = formatVZPhone(btn.getAttribute("data-phone"));
            if (formated) {
                btn.href = `https://t.me/+${formated}`;
                btn.classList.add("ready");
            }
        });
    };
    tablaContactos.on("draw.dt", configurarRedes);
    configurarRedes();
});

window.abrirModalMapas = function(direccion, centro_votacion) {
    if ((!direccion || direccion === "None") && (!centro_votacion || centro_votacion === "None")) {
        Swal.fire({
            icon: "info",
            title: "Sin Datos",
            text: "No hay direcciones."
        });
        return;
    }
    let botonesHTML = '<div style="display:flex; flex-direction:column; gap:12px; margin-top:20px;">';
    const baseMap = "https://www.google.com/maps/search/?api=1&query=";
    if (direccion && direccion !== "None") {
        botonesHTML += `<a href="${baseMap}${encodeURIComponent(direccion)}" target="_blank" style="background:#e74c3c; color:white; padding:15px; border-radius:12px; text-decoration:none; font-weight:bold; display:flex; align-items:center; justify-content:center; gap:8px;"><i class="fas fa-home"></i> Residencia</a>`;
    }
    if (centro_votacion && centro_votacion !== "None") {
        botonesHTML += `<a href="${baseMap}${encodeURIComponent(centro_votacion)}" target="_blank" style="background:#0056b3; color:white; padding:15px; border-radius:12px; text-decoration:none; font-weight:bold; display:flex; align-items:center; justify-content:center; gap:8px;"><i class="fas fa-person-booth"></i> Centro Votación</a>`;
    }
    botonesHTML += "</div>";
    Swal.fire({
        title: "Ubicaciones",
        html: botonesHTML,
        showConfirmButton: false,
        showCloseButton: true
    });
};

window.descargarVCard = function(nombre, tel, dep, cargo) {
    if (!tel || tel === "-" || tel === "None") {
        Swal.fire("Atención", "Sin teléfono registrado.", "warning");
        return;
    }
    if (window.ASICNativo) {
        const params = new URLSearchParams({
            nombre: nombre || "Contacto",
            tel: tel || "",
            dep: dep || "",
            cargo: cargo || ""
        });
        window.location.href = "/mobile/contactos/vcard/?" + params.toString();
        return;
    }
    const vcard = `BEGIN:VCARD\nVERSION:3.0\nFN:${nombre}\nORG:ASIC - ${dep}\nTITLE:${cargo}\nTEL;TYPE=CELL,VOICE:${tel}\nEND:VCARD`;
    const filename = `${nombre.replace(/\s+/g, "_")}_ASIC.vcf`;
    const blob = new Blob([ vcard ], {
        type: "text/vcard"
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    setTimeout(() => {
        URL.revokeObjectURL(url);
        document.body.removeChild(link);
    }, 100);
};

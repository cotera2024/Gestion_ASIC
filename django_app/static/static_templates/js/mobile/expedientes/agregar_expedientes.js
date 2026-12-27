function mostrarErrorInline($field, mensaje) {
    let $group = $field.closest(".col-md-6, .col-md-12, .col-12, .mb-3, .form-group, .phone-wrapper-js");
    if (!$group.length) $group = $field.parent();
    const $btnTrigger = $field.siblings(".exp-native-select-btn");
    $field.addClass("is-invalid").css("border-color", "#e11d48");
    if ($btnTrigger.length) {
        $btnTrigger.css("border-color", "#e11d48");
    }
    let $err = $group.find(".inline-error-msg");
    if (!$err.length) {
        $err = $('<div class="inline-error-msg text-danger small mt-1 font-weight-bold"><i class="fas fa-exclamation-circle mr-1"></i><span></span></div>');
        if ($field.closest(".input-group, .exp-phone-row").length) {
            $field.closest(".input-group, .exp-phone-row").after($err);
        } else if ($btnTrigger.length) {
            $btnTrigger.after($err);
        } else {
            $field.after($err);
        }
    }
    $err.find("span").text(mensaje);
    $err.stop(true, true).fadeIn(150);
}

function limpiarErrorInline($field) {
    let $group = $field.closest(".col-md-6, .col-md-12, .col-12, .mb-3, .form-group, .phone-wrapper-js");
    if (!$group.length) $group = $field.parent();
    const $btnTrigger = $field.siblings(".exp-native-select-btn");
    $field.removeClass("is-invalid").css("border-color", "");
    if ($btnTrigger.length) {
        $btnTrigger.css("border-color", "");
    }
    $group.find(".inline-error-msg").fadeOut(150, function() {
        $(this).remove();
    });
}

const ICONOS_OPCIONES_EXP = {
    documentos_identidad: "fa-id-card",
    carnet_patria: "fa-address-card",
    situacion_militar: "fa-shield-alt",
    residencia: "fa-home",
    datos_bancarios: "fa-university",
    info_academica: "fa-graduation-cap",
    estatus_legal: "fa-balance-scale",
    capacitacion: "fa-chalkboard-teacher",
    experiencia: "fa-briefcase",
    datos_administrativos: "fa-file-contract",
    seguridad_social: "fa-hands-helping",
    salud_perfil: "fa-heartbeat",
    bioseguridad: "fa-biohazard",
    declaracion_patrimonio: "fa-landmark",
    carga_familiar: "fa-users",
    social_uniforme: "fa-tshirt",
    categoria_personalizada: "fa-folder-plus",
    cedula: "fa-id-card",
    pasaporte: "fa-passport",
    rif: "fa-file-invoice"
};

function iconoParaOpcion(val, $select) {
    if (ICONOS_OPCIONES_EXP[val]) return ICONOS_OPCIONES_EXP[val];
    if ($select.hasClass("phone-prefix")) return "fa-phone-alt";
    if ($select.hasClass("category-selector")) return "fa-layer-group";
    return "fa-list-ul";
}

function sincronizarBotonSelect($select) {
    const $btn = $select.siblings(".exp-native-select-btn");
    if (!$btn.length) return;
    const val = $select.val() || "";
    const $opt = $select.find("option:selected");
    const txt = ($opt.length ? $opt.text().trim() : "") || "Seleccione...";
    const esPlaceholder = !val || txt.startsWith("---") || txt.startsWith("Seleccione");
    $btn.toggleClass("has-value", !esPlaceholder);
    $btn.toggleClass("is-placeholder", esPlaceholder);
    $btn.toggleClass("is-disabled", $select.prop("disabled"));
    const iconClass = iconoParaOpcion(val, $select);
    $btn.find(".exp-select-btn-icon i").attr("class", "fas " + iconClass);
    $btn.find(".exp-select-btn-text").text(txt.replace(/^---+\s*|\s*---+$/g, ""));
}

function inicializarSelectoresNativosMovil($scope) {
    const $root = $scope && $scope.length ? $scope : $(document);
    $root.find("select").each(function() {
        const $select = $(this);
        if ($select.closest("#empty-form").length) return;
        if ($select.data("asic-native-ready")) {
            sincronizarBotonSelect($select);
            return;
        }
        $select.data("asic-native-ready", true);
        $select.attr(" style", ($select.attr("style") || "") + "; display: none !important;");
        const esCatMain = $select.hasClass("category-selector");
        const $btn = $(`\n            <button type="button" class="exp-native-select-btn ${esCatMain ? "is-category-main" : ""}">\n                <span class="exp-select-btn-left">\n                    <span class="exp-select-btn-icon"><i class="fas fa-list-ul"></i></span>\n                    <span class="exp-select-btn-text">Seleccione...</span>\n                </span>\n                <span class="exp-select-btn-arrow"><i class="fas fa-chevron-down"></i></span>\n            </button>\n        `);
        $select.after($btn);
        sincronizarBotonSelect($select);
        $select.on("change.asicNativeSelect", function() {
            sincronizarBotonSelect($select);
            limpiarErrorInline($select);
        });
    });
}

function abrirSheetSelectorMovil($select) {
    if ($select.prop("disabled")) return;
    $(".asic-select-backdrop").remove();
    let titulo = "Seleccione una opción";
    const $group = $select.closest(".mb-3, .mb-2, .col-12, .col-md-6, .form-group");
    if ($group.length) {
        const rawLabel = $group.find("label").first().text().replace(/\*/g, "").trim();
        if (rawLabel) titulo = rawLabel;
    }
    const totalOpciones = $select.find("option").length;
    const mostrarBuscador = totalOpciones > 6;
    const valorActual = $select.val() || "";
    const $backdrop = $(`\n        <div class="asic-select-backdrop" role="dialog" aria-modal="true">\n            <div class="asic-select-sheet">\n                <div class="asic-sheet-pill"></div>\n                <div class="asic-sheet-header">\n                    <h3 class="asic-sheet-title text-truncate">${titulo}</h3>\n                    <button type="button" class="asic-sheet-close" aria-label="Cerrar"><i class="fas fa-times"></i></button>\n                </div>\n                ${mostrarBuscador ? `\n                <div class="asic-sheet-search-wrap position-relative">\n                    <i class="fas fa-search asic-sheet-search-icon"></i>\n                    <input type="search" class="asic-sheet-search" placeholder="Buscar opción..." autocomplete="off">\n                </div>` : ""}\n                <div class="asic-sheet-list"></div>\n            </div>\n        </div>\n    `);
    const $list = $backdrop.find(".asic-sheet-list");
    function renderElementoOpcion($opt) {
        const val = $opt.attr("value") !== undefined ? $opt.attr("value") : $opt.val();
        const rawText = $opt.text().trim();
        if (val === "" && (rawText.startsWith("---") || rawText === "---------")) {
            return;
        }
        const labelLimpio = rawText.replace(/^---+\s*|\s*---+$/g, "");
        const seleccionado = String(val) === String(valorActual) && val !== "";
        const icon = iconoParaOpcion(val, $select);
        const $item = $(`\n            <button type="button" class="asic-sheet-option ${seleccionado ? "is-selected" : ""}" data-val="${String(val).replace(/"/g, "&quot;")}" data-search="${labelLimpio.toLowerCase()}">\n                <span class="asic-sheet-opt-left">\n                    <span class="asic-sheet-opt-icon"><i class="fas ${icon}"></i></span>\n                    <span class="asic-sheet-opt-label">${labelLimpio}</span>\n                </span>\n                ${seleccionado ? '<i class="fas fa-check-circle asic-sheet-opt-check"></i>' : ""}\n            </button>\n        `);
        $list.append($item);
    }
    $select.children().each(function() {
        const tag = this.tagName.toLowerCase();
        if (tag === "optgroup") {
            const groupLabel = $(this).attr("label") || "";
            if (groupLabel) {
                $list.append(`<div class="asic-sheet-group-label">${groupLabel}</div>`);
            }
            $(this).children("option").each(function() {
                renderElementoOpcion($(this));
            });
        } else if (tag === "option") {
            renderElementoOpcion($(this));
        }
    });
    $("body").addClass("asic-select-open").append($backdrop);
    requestAnimationFrame(function() {
        $backdrop.addClass("is-open");
    });
    function cerrarSheet() {
        $backdrop.removeClass("is-open");
        $("body").removeClass("asic-select-open");
        setTimeout(function() {
            $backdrop.remove();
        }, 220);
    }
    $backdrop.on("click", function(e) {
        if ($(e.target).is(".asic-select-backdrop") || $(e.target).closest(".asic-sheet-close, .asic-sheet-pill").length) {
            cerrarSheet();
        }
    });
    $backdrop.on("click", ".asic-sheet-option", function() {
        const nuevoVal = $(this).attr("data-val");
        if (navigator.vibrate) {
            try {
                navigator.vibrate(8);
            } catch (_) {}
        }
        $select.val(nuevoVal).trigger("change");
        sincronizarBotonSelect($select);
        cerrarSheet();
    });
    $backdrop.on("input", ".asic-sheet-search", function() {
        const q = ($(this).val() || "").toLowerCase().trim();
        $backdrop.find(".asic-sheet-option").each(function() {
            const txt = $(this).attr("data-search") || "";
            $(this).toggle(!q || txt.indexOf(q) !== -1);
        });
        $backdrop.find(".asic-sheet-group-label").toggle(!q);
    });
}

$(document).ready(function() {
    let formCount = parseInt($("#id_form-TOTAL_FORMS").val());
    const $container = $("#formset-container");
    inicializarSelectoresNativosMovil($container);
    $(document).on("click", ".exp-native-select-btn", function(e) {
        e.preventDefault();
        const $select = $(this).siblings("select").first();
        if ($select.length) {
            abrirSheetSelectorMovil($select);
        }
    });
    $container.on("change", ".select-tipo-doc", function() {
        const $card = $(this).closest(".detalle-categoria");
        const $numInput = $card.find(".input-doc-identidad");
        const tipo = $(this).val();
        if (!$numInput.length) return;
        limpiarErrorInline($numInput);
        if (tipo === "cedula") {
            let clean = $numInput.val().replace(/[^0-9]/g, "").slice(0, 9);
            $numInput.val(clean);
            $numInput.attr("placeholder", "7 a 9 dígitos numéricos (Ej: 12345678)");
            $numInput.attr("maxlength", "9");
            $numInput.attr("inputmode", "numeric");
        } else if (tipo === "rif") {
            let clean = $numInput.val().toUpperCase().replace(/[^VEJPG0-9]/g, "").slice(0, 10);
            $numInput.val(clean);
            $numInput.attr("placeholder", "Letra V/E/J/P/G + 9 dígitos (Ej: V123456789)");
            $numInput.attr("maxlength", "10");
            $numInput.removeAttr("inputmode");
        } else if (tipo === "pasaporte") {
            let clean = $numInput.val().toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 15);
            $numInput.val(clean);
            $numInput.attr("placeholder", "6 a 15 caracteres alfanuméricos");
            $numInput.attr("maxlength", "15");
            $numInput.removeAttr("inputmode");
        } else {
            $numInput.attr("placeholder", "Seleccione primero el tipo de documento");
        }
    });
    $container.on("input", ".input-doc-identidad", function() {
        const $this = $(this);
        const $card = $this.closest(".detalle-categoria");
        const $tipoSelect = $card.find(".select-tipo-doc");
        const tipo = $tipoSelect.val();
        let val = $this.val();
        if (tipo === "cedula") {
            let clean = val.replace(/[^0-9]/g, "").slice(0, 9);
            if (val !== clean) {
                $this.val(clean);
                mostrarErrorInline($this, "Para Cédula solo se permiten números (máx. 9 dígitos).");
            } else {
                limpiarErrorInline($this);
            }
        } else if (tipo === "rif") {
            let upper = val.toUpperCase();
            let clean = "";
            for (let i = 0; i < upper.length && clean.length < 10; i++) {
                const ch = upper[i];
                if (clean.length === 0) {
                    if ("VEJPG".includes(ch)) clean += ch;
                } else {
                    if (/[0-9]/.test(ch)) clean += ch;
                }
            }
            if (val !== clean) {
                $this.val(clean);
                mostrarErrorInline($this, "Formato RIF: Inicie con V, E, J, P o G seguido de hasta 9 dígitos.");
            } else {
                limpiarErrorInline($this);
            }
        } else if (tipo === "pasaporte") {
            let clean = val.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 15);
            if (val !== clean) {
                $this.val(clean);
                mostrarErrorInline($this, "Para Pasaporte solo se permiten letras y números sin espacios.");
            } else {
                limpiarErrorInline($this);
            }
        } else {
            let clean = val.toUpperCase().replace(/[^A-Z0-9\-]/g, "");
            if (val !== clean) $this.val(clean);
        }
    });
    $container.on("input", ".input-numeric", function() {
        const $this = $(this);
        let original = $this.val();
        let clean = original.replace(/[^0-9]/g, "");
        if (original !== clean) {
            $this.val(clean);
            mostrarErrorInline($this, "Este campo solo admite dígitos numéricos.");
        } else {
            limpiarErrorInline($this);
        }
    });
    $container.on("input", ".input-letters-only, .input-parentesco-otro", function() {
        const $this = $(this);
        let original = $this.val();
        let clean = original.replace(/[^a-zA-ZáéíóúÁÉÍÓÚñÑüÜ\s\.\-]/g, "");
        if (original !== clean) {
            $this.val(clean);
            mostrarErrorInline($this, "Este campo solo permite letras y espacios.");
        } else {
            limpiarErrorInline($this);
        }
    });
    $container.on("change input", 'input[type="date"]', function() {
        const $this = $(this);
        const val = $this.val();
        if (!val) {
            limpiarErrorInline($this);
            return;
        }
        const name = $this.attr("name") || "";
        const $subform = $this.closest(".detalle-categoria");
        const categoria = $this.closest(".formset-form").find(".category-selector").val();
        if (!window.ASICValidacionesVE) return;
        const fechaCheck = window.ASICValidacionesVE.validarFechaInput(val, name, categoria);
        if (!fechaCheck.valido) {
            mostrarErrorInline($this, fechaCheck.mensaje);
            return;
        }
        const parCheck = window.ASICValidacionesVE.validarParFechas($subform);
        if (!parCheck.valido && (name.includes("vencimiento") || name.includes("culminacion") || name.includes("fin") || name.includes("egreso") || name.includes("emision") || name.includes("inicio") || name.includes("ingreso"))) {
            mostrarErrorInline($this, parCheck.mensaje);
            return;
        }
        limpiarErrorInline($this);
    });
    $container.on("input change", ".phone-prefix, .phone-number", function() {
        const $wrapper = $(this).closest(".phone-wrapper-js");
        const prefix = $wrapper.find(".phone-prefix").val();
        const number = $wrapper.find(".phone-number").val();
        const $hiddenInput = $wrapper.find(".telefono-final");
        if (prefix && number) {
            $hiddenInput.val(prefix + number);
            if (number.length === 7) {
                limpiarErrorInline($wrapper.find(".phone-number"));
            }
        } else {
            $hiddenInput.val("");
        }
    });
    $container.on("change", ".toggle-parentesco-trigger", function() {
        const $subform = $(this).closest(".detalle-categoria");
        const $especificarInput = $subform.find(".input-parentesco-otro");
        if ($(this).val() === "otro") {
            $especificarInput.prop("disabled", false).focus();
        } else {
            $especificarInput.prop("disabled", true).val("");
            limpiarErrorInline($especificarInput);
        }
    });
    $container.on("change", ".toggle-detalles-formales-trigger", function() {
        const $subform = $(this).closest(".detalle-categoria");
        const $camposFormales = $subform.find(".campo-detalle-formal-js");
        if ($(this).is(":checked")) {
            $camposFormales.slideDown(200);
        } else {
            $camposFormales.slideUp(200, function() {
                $(this).find("input").val("");
            });
        }
    });
    $container.on("change", ".select-tipo-bioseguridad-js", function() {
        const $subform = $(this).closest(".detalle-categoria");
        const $campoEspecificar = $subform.find(".campo-especificar-bioseguridad-js");
        if ($(this).val() === "otro") {
            $campoEspecificar.slideDown(200, function() {
                $(this).find("input").focus();
            });
        } else {
            $campoEspecificar.slideUp(200, function() {
                $(this).find("input").val("");
                limpiarErrorInline($(this).find("input"));
            });
        }
    });
    $container.on("change", ".category-selector", function() {
        const $select = $(this);
        const categoria = $select.val();
        const $formCard = $select.closest(".formset-form");
        const prefix = $formCard.attr("data-prefix");
        const $subContainer = $formCard.find(".subform-container");
        sincronizarBotonSelect($select);
        limpiarErrorInline($select);
        if (categoria) {
            $subContainer.html('<div class="text-center py-4 text-primary"><i class="fas fa-circle-notch fa-spin fa-lg mb-2"></i><div class="small font-weight-bold">Cargando campos de la categoría...</div></div>');
            $.ajax({
                url: window.URL_CARGAR_SUBFORM,
                data: {
                    categoria: categoria,
                    prefix: prefix
                },
                success: function(response) {
                    $subContainer.hide().html(response.html).fadeIn(220);
                    inicializarSelectoresNativosMovil($subContainer);
                    $subContainer.find(".select-tipo-doc").trigger("change");
                    $subContainer.find(".toggle-detalles-formales-trigger").trigger("change");
                    $subContainer.find(".select-tipo-bioseguridad-js").trigger("change");
                },
                error: function() {
                    $subContainer.html('<div class="alert alert-danger p-2 small mb-0"><i class="fas fa-exclamation-triangle mr-1"></i> Error al cargar los campos. Intente de nuevo.</div>');
                }
            });
        } else {
            $subContainer.html('<div class="exp-empty-subform"><i class="fas fa-hand-point-up mb-1"></i><span>Seleccione una categoría arriba para desplegar sus campos.</span></div>');
        }
    });
    $container.on("click", ".btn-toggle-nota", function() {
        const $notaBox = $(this).closest(".complementario-box").find(".anotacion-container");
        $notaBox.slideToggle(200, function() {
            if ($notaBox.is(":visible")) {
                $notaBox.find("textarea").focus();
            }
        });
    });
    $container.on("click", ".btn-trigger-upload", function(e) {
        e.preventDefault();
        const $btn = $(this);
        const source = $btn.data("source") || "archivo";
        const $tempInput = $btn.closest(".file-manager-container").find(".temp-file-input");
        if (source === "camara") {
            $tempInput.attr("accept", "image/*");
            $tempInput.attr("capture", "environment");
        } else if (source === "galeria") {
            $tempInput.attr("accept", "image/*");
            $tempInput.removeAttr("capture");
        } else {
            $tempInput.attr("accept", "application/pdf,image/*,.pdf,.jpg,.jpeg,.png,.webp");
            $tempInput.removeAttr("capture");
        }
        $tempInput.trigger("click");
    });
    $(document).on("click", ".btn-widget-media-pick", function(e) {
        e.preventDefault();
        const $btn = $(this);
        const mode = $btn.data("mode") || "archivo";
        const $wrap = $btn.closest(".modern-file-widget-wrap");
        const $fileInput = $wrap.find('input[type="file"]');
        if (!$fileInput.length) return;
        if (mode === "camara") {
            $fileInput.attr("accept", "image/*");
            $fileInput.attr("capture", "environment");
        } else if (mode === "galeria") {
            $fileInput.attr("accept", "image/*");
            $fileInput.removeAttr("capture");
        } else {
            $fileInput.attr("accept", "application/pdf,image/*,.pdf,.jpg,.jpeg,.png,.webp");
            $fileInput.removeAttr("capture");
        }
        $fileInput.trigger("click");
    });
    function syncAllFiles($manager) {
        const dt = new DataTransfer;
        const $visualList = $manager.find(".file-list-visual");
        const $finalInput = $manager.find(".final-input-storage")[0];
        $visualList.find(".file-item-row").each(function() {
            const fileObj = $(this).data("file-obj");
            const customName = $(this).find(".file-name-input").val().trim();
            if (fileObj) {
                const ext = fileObj.name.includes(".") ? "." + fileObj.name.split(".").pop() : "";
                let finalName = customName;
                if (!finalName.toLowerCase().endsWith(ext.toLowerCase())) {
                    finalName += ext;
                }
                const renamedFile = new File([ fileObj ], finalName, {
                    type: fileObj.type
                });
                dt.items.add(renamedFile);
            }
        });
        $finalInput.files = dt.files;
    }
    $container.on("change", ".temp-file-input", function() {
        const files = this.files;
        const $manager = $(this).closest(".file-manager-container");
        const $visualList = $manager.find(".file-list-visual");
        for (let i = 0; i < files.length; i++) {
            const f = files[i];
            const nameWithoutExt = f.name.includes(".") ? f.name.substring(0, f.name.lastIndexOf(".")) : f.name;
            const esPdf = f.type && f.type.includes("pdf") || f.name.toLowerCase().endsWith(".pdf");
            const iconClass = esPdf ? "fa-file-pdf text-danger" : "fa-file-image text-primary";
            const $row = $(`\n                <div class="file-item-row">\n                    <i class="fas ${iconClass}"></i>\n                    <span class="file-name-display">${f.name}</span>\n                    <input type="text" class="form-control file-name-input" value="${nameWithoutExt}">\n                    <div class="file-actions">\n                        <button type="button" class="btn-edit-name" title="Renombrar"><i class="fas fa-pencil-alt"></i></button>\n                        <button type="button" class="btn-save-name" style="display:none; color:#059669;" title="Confirmar"><i class="fas fa-check"></i></button>\n                        <button type="button" class="btn-delete-file" title="Eliminar"><i class="fas fa-times"></i></button>\n                    </div>\n                </div>\n            `);
            $row.data("file-obj", f);
            $visualList.append($row);
        }
        syncAllFiles($manager);
        $(this).val("");
    });
    $container.on("click", ".btn-edit-name", function() {
        const $row = $(this).closest(".file-item-row");
        $row.find(".file-name-display").hide();
        $row.find(".file-name-input").show().focus().select();
        $(this).hide();
        $row.find(".btn-save-name").show();
    });
    function saveFileName($row) {
        const fileObj = $row.data("file-obj");
        const ext = fileObj.name.includes(".") ? "." + fileObj.name.split(".").pop() : "";
        let newName = $row.find(".file-name-input").val().trim() || "documento";
        $row.find(".file-name-display").text(newName + ext).show();
        $row.find(".file-name-input").hide();
        $row.find(".btn-save-name").hide();
        $row.find(".btn-edit-name").show();
        syncAllFiles($row.closest(".file-manager-container"));
    }
    $container.on("click", ".btn-save-name", function() {
        saveFileName($(this).closest(".file-item-row"));
    });
    $container.on("keypress", ".file-name-input", function(e) {
        if (e.which === 13) {
            e.preventDefault();
            saveFileName($(this).closest(".file-item-row"));
        }
    });
    $container.on("click", ".btn-delete-file", function() {
        const $manager = $(this).closest(".file-manager-container");
        $(this).closest(".file-item-row").fadeOut(180, function() {
            $(this).remove();
            syncAllFiles($manager);
        });
    });
    function validarSubformularioMobile() {
        let esValido = true;
        let primerErrorMsg = "";
        let $primerCampoError = null;
        function registrarFallo($campo, msg) {
            esValido = false;
            mostrarErrorInline($campo, msg);
            if (!primerErrorMsg) {
                primerErrorMsg = msg;
                $primerCampoError = $campo;
            }
        }
        $container.find(".formset-form").each(function(idx) {
            const $card = $(this);
            const numBloque = idx + 1;
            const $catSelect = $card.find(".category-selector");
            const categoria = $catSelect.val();
            if (!categoria) {
                registrarFallo($catSelect, `Seleccione una categoría en el bloque #${numBloque}.`);
                return;
            }
            if (categoria === "documentos_identidad") {
                const $tipoSelect = $card.find(".select-tipo-doc");
                const $numInput = $card.find(".input-doc-identidad");
                const tipo = $tipoSelect.val();
                const numero = ($numInput.val() || "").trim();
                if (!tipo) {
                    registrarFallo($tipoSelect, "Seleccione el tipo de documento (Cédula, Pasaporte o RIF).");
                }
                if (!numero) {
                    registrarFallo($numInput, "Ingrese el número del documento de identidad.");
                } else if (tipo === "cedula" && (!/^\d+$/.test(numero) || numero.length < 7 || numero.length > 9)) {
                    registrarFallo($numInput, `La Cédula "${numero}" debe tener entre 7 y 9 dígitos numéricos.`);
                } else if (tipo === "rif" && !/^[VEJPG]\d{8,9}$/i.test(numero)) {
                    registrarFallo($numInput, `El RIF "${numero}" debe iniciar con V, E, J, P o G seguido de 8 o 9 dígitos.`);
                } else if (tipo === "pasaporte" && (!/^[A-Z0-9]+$/i.test(numero) || numero.length < 6 || numero.length > 15)) {
                    registrarFallo($numInput, `El Pasaporte "${numero}" debe tener entre 6 y 15 caracteres alfanuméricos.`);
                }
            }
            if (categoria === "carnet_patria") {
                const $codigo = $card.find('input[name$="-codigo"]');
                const $serial = $card.find('input[name$="-serial"]');
                if ($codigo.val() && $codigo.val().trim().length !== 10) {
                    registrarFallo($codigo, "El Código del Carnet de la Patria debe tener exactamente 10 dígitos.");
                }
                if ($serial.val() && $serial.val().trim().length !== 10) {
                    registrarFallo($serial, "El Serial del Carnet de la Patria debe tener exactamente 10 dígitos.");
                }
            }
            if (categoria === "datos_bancarios") {
                const $cuenta = $card.find('input[name$="-numero_cuenta"]');
                if ($cuenta.val() && $cuenta.val().trim().length !== 20) {
                    registrarFallo($cuenta, "El Número de Cuenta Bancaria debe tener exactamente 20 dígitos.");
                }
            }
            if (categoria === "residencia") {
                const $phoneNum = $card.find(".phone-number");
                const $phonePrefix = $card.find(".phone-prefix");
                if ($phonePrefix.val() && !$phoneNum.val() || !$phonePrefix.val() && $phoneNum.val()) {
                    registrarFallo($phoneNum, "Complete tanto el código de operadora como los 7 dígitos del teléfono.");
                } else if ($phoneNum.val() && $phoneNum.val().trim().length !== 7) {
                    registrarFallo($phoneNum, "El número telefónico debe tener exactamente 7 dígitos después del código.");
                }
            }
            if (window.ASICValidacionesVE) {
                const $subform = $card.find(".detalle-categoria");
                if ($subform.length) {
                    const resSub = window.ASICValidacionesVE.validarSubformulario($subform, categoria);
                    if (!resSub.valido) {
                        registrarFallo(resSub.$campo || $card.find("input, select").first(), resSub.mensaje);
                    }
                }
            }
        });
        if (!esValido && $primerCampoError) {
            const $scrollTarget = $primerCampoError.siblings(".exp-native-select-btn").length ? $primerCampoError.siblings(".exp-native-select-btn") : $primerCampoError;
            $("html, body").animate({
                scrollTop: Math.max(0, $scrollTarget.offset().top - 130)
            }, 300);
            if ($primerCampoError.is(":visible")) {
                $primerCampoError.focus();
            }
            if (typeof Swal !== "undefined") {
                Swal.fire({
                    icon: "warning",
                    title: "Verifique los datos",
                    text: primerErrorMsg,
                    confirmButtonColor: "#2563eb"
                });
            }
        }
        return esValido;
    }
    $("#expedientes-formset").on("submit", function(e) {
        if (!validarSubformularioMobile()) {
            e.preventDefault();
            return false;
        }
    });
    $("#add-form").click(function() {
        const newFormHtml = $("#empty-form").html().replace(/__prefix__/g, formCount);
        const $newForm = $(newFormHtml);
        $container.append($newForm);
        inicializarSelectoresNativosMovil($newForm);
        $newForm.hide().slideDown(220);
        formCount++;
        $("#id_form-TOTAL_FORMS").val(formCount);
        $("html, body").animate({
            scrollTop: Math.max(0, $newForm.offset().top - 90)
        }, 300);
    });
    function reindexarFormset() {
        const $forms = $container.find(".formset-form");
        $forms.each(function(idx) {
            const $f = $(this);
            const oldPrefix = $f.attr("data-prefix");
            const newPrefix = "form-" + idx;
            if (oldPrefix && oldPrefix !== newPrefix) {
                $f.attr("data-prefix", newPrefix);
                const regex = new RegExp(oldPrefix.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "g");
                $f.find("[name], [id], label[for]").each(function() {
                    const $el = $(this);
                    if ($el.attr("name")) $el.attr("name", $el.attr("name").replace(regex, newPrefix));
                    if ($el.attr("id")) $el.attr("id", $el.attr("id").replace(regex, newPrefix));
                    if ($el.attr("for")) $el.attr("for", $el.attr("for").replace(regex, newPrefix));
                });
            }
        });
        formCount = $forms.length;
        $("#id_form-TOTAL_FORMS").val(formCount);
    }
    $container.on("click", ".remove-form", function() {
        if ($(".formset-form", $container).length > 1) {
            $(this).closest(".formset-form").slideUp(220, function() {
                $(this).remove();
                reindexarFormset();
            });
        } else {
            if (typeof Swal !== "undefined") {
                Swal.fire({
                    icon: "info",
                    title: "Categoría requerida",
                    text: "Debe mantener al menos un bloque de categoría activo.",
                    confirmButtonColor: "#2563eb"
                });
            }
        }
    });
    $(document).on("change", ".input-file-nuevo-soporte", function() {
        const file = this.files && this.files[0];
        const $wrap = $(this).closest(".modern-file-widget-wrap, .form-group, .file-field-wrapper-js");
        const $previewCard = $wrap.find(".live-file-preview-card");
        const $label = $(this).next(".custom-file-label");
        if (!file) {
            $previewCard.hide();
            return;
        }
        const sizeKB = (file.size / 1024).toFixed(1);
        $label.html('<i class="fas fa-check-circle text-success mr-1"></i> ' + file.name);
        if ($previewCard.length) {
            $previewCard.find(".live-file-name").text(file.name);
            $previewCard.find(".live-file-size").text(sizeKB + " KB");
            const $img = $previewCard.find(".live-img-preview");
            const $icon = $previewCard.find(".default-icon");
            if (file.type && file.type.startsWith("image/")) {
                const reader = new FileReader;
                reader.onload = function(ev) {
                    $img.attr("src", ev.target.result).show();
                    $icon.hide();
                };
                reader.readAsDataURL(file);
            } else {
                $img.hide();
                const isPdf = file.type && file.type.includes("pdf") || file.name.toLowerCase().endsWith(".pdf");
                $icon.attr("class", isPdf ? "fas fa-file-pdf text-danger fa-lg default-icon" : "fas fa-file-alt text-primary fa-lg default-icon").show();
            }
            $previewCard.css("display", "flex").hide().fadeIn(180);
        }
    });
    $(document).on("click", ".btn-clear-live-file", function(e) {
        e.preventDefault();
        const $card = $(this).closest(".live-file-preview-card");
        const $wrap = $(this).closest(".modern-file-widget-wrap, .form-group, .file-field-wrapper-js");
        const $input = $wrap.find('input[type="file"]');
        const $label = $wrap.find(".custom-file-label");
        $input.val("");
        $card.hide();
        $label.text("Seleccionar archivo...");
    });
});

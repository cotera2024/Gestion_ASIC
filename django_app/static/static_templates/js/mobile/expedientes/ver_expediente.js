function sincronizarBotonSelectEdicion($select) {
    const $btn = $select.siblings(".exp-native-select-btn");
    if (!$btn.length) return;
    const val = $select.val() || "";
    const $opt = $select.find("option:selected");
    const txt = ($opt.length ? $opt.text().trim() : "") || "Seleccione...";
    const esPlaceholder = !val || txt.startsWith("---") || txt.startsWith("Seleccione");
    $btn.toggleClass("has-value", !esPlaceholder);
    $btn.toggleClass("is-placeholder", esPlaceholder);
    $btn.toggleClass("is-disabled", $select.prop("disabled"));
    $btn.find(".exp-select-btn-text").text(txt.replace(/^---+\s*|\s*---+$/g, ""));
}

function inicializarSelectsEdicionMovil($scope) {
    const $root = $scope && $scope.length ? $scope : $(".vista-mobile-edicion");
    $root.find("select").each(function() {
        const $select = $(this);
        if ($select.data("asic-native-ready")) {
            sincronizarBotonSelectEdicion($select);
            return;
        }
        $select.data("asic-native-ready", true);
        $select.attr("style", ($select.attr("style") || "") + "; display: none !important;");
        const $btn = $(`\n        <button type="button" class="exp-native-select-btn">\n          <span class="exp-select-btn-left">\n            <span class="exp-select-btn-icon"><i class="fas fa-list-ul"></i></span>\n            <span class="exp-select-btn-text">Seleccione...</span>\n          </span>\n          <span class="exp-select-btn-arrow"><i class="fas fa-chevron-down"></i></span>\n        </button>\n      `);
        $select.after($btn);
        sincronizarBotonSelectEdicion($select);
        $select.on("change.asicNativeSelect", function() {
            sincronizarBotonSelectEdicion($select);
        });
    });
}

$(document).on("click", ".exp-native-select-btn", function(e) {
    e.preventDefault();
    const $select = $(this).siblings("select").first();
    if (!$select.length || $select.prop("disabled")) return;
    $(".asic-select-backdrop").remove();
    let titulo = "Seleccione una opción";
    const $group = $select.closest(".mb-2, .mb-3, .form-group");
    if ($group.length) {
        const rawLabel = $group.find("label").first().text().replace(/\*/g, "").trim();
        if (rawLabel) titulo = rawLabel;
    }
    const totalOpciones = $select.find("option").length;
    const mostrarBuscador = totalOpciones > 6;
    const valorActual = $select.val() || "";
    const $backdrop = $(`\n      <div class="asic-select-backdrop" role="dialog" aria-modal="true">\n        <div class="asic-select-sheet">\n          <div class="asic-sheet-pill"></div>\n          <div class="asic-sheet-header">\n            <h3 class="asic-sheet-title text-truncate">${titulo}</h3>\n            <button type="button" class="asic-sheet-close" aria-label="Cerrar"><i class="fas fa-times"></i></button>\n          </div>\n          ${mostrarBuscador ? `\n          <div class="asic-sheet-search-wrap position-relative">\n            <i class="fas fa-search asic-sheet-search-icon"></i>\n            <input type="search" class="asic-sheet-search" placeholder="Buscar opción..." autocomplete="off">\n          </div>` : ""}\n          <div class="asic-sheet-list"></div>\n        </div>\n      </div>\n    `);
    const $list = $backdrop.find(".asic-sheet-list");
    $select.find("option").each(function() {
        const $opt = $(this);
        const val = $opt.attr("value") !== undefined ? $opt.attr("value") : $opt.val();
        const rawText = $opt.text().trim();
        if (val === "" && (rawText.startsWith("---") || rawText === "---------")) return;
        const labelLimpio = rawText.replace(/^---+\s*|\s*---+$/g, "");
        const seleccionado = String(val) === String(valorActual) && val !== "";
        $list.append(`\n        <button type="button" class="asic-sheet-option ${seleccionado ? "is-selected" : ""}" data-val="${String(val).replace(/"/g, "&quot;")}" data-search="${labelLimpio.toLowerCase()}">\n          <span class="asic-sheet-opt-left">\n            <span class="asic-sheet-opt-icon"><i class="fas fa-list-ul"></i></span>\n            <span class="asic-sheet-opt-label">${labelLimpio}</span>\n          </span>\n          ${seleccionado ? '<i class="fas fa-check-circle asic-sheet-opt-check"></i>' : ""}\n        </button>\n      `);
    });
    $("body").append($backdrop);
    requestAnimationFrame(function() {
        $backdrop.addClass("is-open");
    });
    function cerrar() {
        $backdrop.removeClass("is-open");
        setTimeout(function() {
            $backdrop.remove();
        }, 220);
    }
    $backdrop.on("click", function(ev) {
        if ($(ev.target).is(".asic-select-backdrop") || $(ev.target).closest(".asic-sheet-close, .asic-sheet-pill").length) cerrar();
    });
    $backdrop.on("click", ".asic-sheet-option", function() {
        const nuevoVal = $(this).attr("data-val");
        if (navigator.vibrate) {
            try {
                navigator.vibrate(8);
            } catch (_) {}
        }
        $select.val(nuevoVal).trigger("change");
        sincronizarBotonSelectEdicion($select);
        cerrar();
    });
    $backdrop.on("input", ".asic-sheet-search", function() {
        const q = ($(this).val() || "").toLowerCase().trim();
        $backdrop.find(".asic-sheet-option").each(function() {
            const txt = $(this).attr("data-search") || "";
            $(this).toggle(!q || txt.indexOf(q) !== -1);
        });
    });
});

$(document).on("click", ".btn-toggle-mobile-editar", function(e) {
    e.preventDefault();
    const expId = $(this).data("id");
    const $det = $("#vistaMobileDetalle_" + expId);
    const $ed = $("#vistaMobileEdicion_" + expId);
    const $txt = $(this).find(".btn-text");
    const $icon = $(this).find("i");
    if ($ed.is(":visible")) {
        $ed.hide();
        $det.fadeIn(150);
        $txt.text("Editar");
        $icon.removeClass("fa-eye").addClass("fa-edit");
        $(this).removeClass("btn-outline-secondary").addClass("btn-outline-primary");
    } else {
        $det.hide();
        $ed.fadeIn(150);
        $txt.text("Detalle");
        $icon.removeClass("fa-edit").addClass("fa-eye");
        $(this).removeClass("btn-outline-primary").addClass("btn-outline-secondary");
        inicializarSelectsEdicionMovil($ed);
        $ed.find(".select-tipo-doc").trigger("change");
        $ed.find(".toggle-detalles-formales-trigger").trigger("change");
        $ed.find(".select-tipo-bioseguridad-js").trigger("change");
    }
});

$(document).on("change", ".toggle-detalles-formales-trigger", function() {
    const $form = $(this).closest("form, .detalle-categoria");
    if ($(this).is(":checked")) {
        $form.find(".campo-detalle-formal-js").slideDown(200);
    } else {
        $form.find(".campo-detalle-formal-js").slideUp(200);
    }
});

$(document).on("change", ".select-tipo-bioseguridad-js", function() {
    const $form = $(this).closest("form, .detalle-categoria");
    if ($(this).val() === "otro") {
        $form.find(".campo-especificar-bioseguridad-js").slideDown(200);
    } else {
        $form.find(".campo-especificar-bioseguridad-js").slideUp(200);
    }
});

$(document).on("click", ".btn-cancelar-mobile-edicion", function(e) {
    e.preventDefault();
    const expId = $(this).data("id");
    const $det = $("#vistaMobileDetalle_" + expId);
    const $ed = $("#vistaMobileEdicion_" + expId);
    const $btn = $("#btnToggleMobileEdit_" + expId);
    $ed.hide();
    $det.fadeIn(150);
    if ($btn.length) {
        $btn.find(".btn-text").text("Editar");
        $btn.find("i").removeClass("fa-eye").addClass("fa-edit");
        $btn.removeClass("btn-outline-secondary").addClass("btn-outline-primary");
    }
});

$(".mobile-dedicado-modal").on("hidden.bs.modal", function() {
    const $m = $(this);
    const expId = $m.attr("id").replace("modalMobileDedicado_", "");
    $("#vistaMobileEdicion_" + expId).hide();
    $("#vistaMobileDetalle_" + expId).show();
    const $btn = $("#btnToggleMobileEdit_" + expId);
    if ($btn.length) {
        $btn.find(".btn-text").text("Editar");
        $btn.find("i").removeClass("fa-eye").addClass("fa-edit");
        $btn.removeClass("btn-outline-secondary").addClass("btn-outline-primary");
    }
});

const abrirMobileId = window.EXPEDIENTE_ABRIR_ID || sessionStorage.getItem("asic_expediente_abrir");

if (abrirMobileId) {
    sessionStorage.removeItem("asic_expediente_abrir");
    const $mob = $("#modalMobileDedicado_" + abrirMobileId);
    if ($mob.length) {
        if ($mob.parent()[0] !== document.body) {
            $mob.appendTo("body");
        }
        $mob.modal("show");
    }
}

$("#btnMobileMosaico").on("click", function() {
    $(this).addClass("btn-primary active").removeClass("btn-light");
    $("#btnMobileCategoria").removeClass("btn-primary active").addClass("btn-light");
    $("#contenedorMobileMosaico").show();
    $("#contenedorMobileCategoria").hide();
});

$("#btnMobileCategoria").on("click", function() {
    $(this).addClass("btn-primary active").removeClass("btn-light");
    $("#btnMobileMosaico").removeClass("btn-primary active").addClass("btn-light");
    $("#contenedorMobileMosaico").hide();
    $("#contenedorMobileCategoria").show();
});

$(document).on("click", ".btn-abrir-mobile-exp", function(e) {
    if ($(e.target).closest(".mobile-btn-delete, .btn-eliminar-trigger, .mobile-btn-export, .btn-exportar-single-trigger").length) return;
    const expId = $(this).data("id");
    if (expId) {
        const $m = $("#modalMobileDedicado_" + expId);
        if ($m.length) {
            if ($m.parent()[0] !== document.body) {
                $m.appendTo("body");
            }
            $m.modal("show");
        }
    }
});

$(document).on("click", ".btn-exportar-single-trigger", function(e) {
    e.preventDefault();
    e.stopPropagation();
    const expId = $(this).data("id") || "";
    const titulo = $(this).data("titulo") || "Documento";
    const cat = $(this).data("cat") || "Expediente";
    const urlPdf = $(this).data("url-pdf") || "#";
    const urlZip = $(this).data("url-zip") || "#";
    const urlPrint = $(this).data("url-print") || "#";
    const mailSubject = $(this).data("mail-subject") || "";
    const mailBody = $(this).data("mail-body") || "";
    const urlCorreo = $(this).data("url-correo") || "#";
    $("#modalExportarIndividualTitulo").text(titulo);
    $("#modalExportarIndividualSubtitulo").text(cat);
    $("#btnExportarIndividualPdf").attr("href", urlPdf);
    $("#btnExportarIndividualZip").attr("href", urlZip);
    $("#btnExportarIndividualPrint").attr("href", urlPrint);
    const sep = urlCorreo.includes("?") ? "&" : "?";
    const urlAsic = urlCorreo + sep + "asunto=" + encodeURIComponent(mailSubject) + "&mensaje=" + encodeURIComponent(mailBody) + (expId ? "&expediente_id=" + encodeURIComponent(expId) : "");
    $("#btnExportarIndividualMailAsic").attr("href", urlAsic);
    const $modal = $("#modalExportarExpedienteIndividual");
    if ($modal.parent()[0] !== document.body) {
        $modal.appendTo("body");
    }
    $modal.modal("show");
});

$(document).on("click", ".btn-export-descarga", function() {
    const $btn = $(this);
    if ($btn.data("descargando")) return false;
    const origHtml = $btn.html();
    $btn.data("descargando", true).addClass("disabled").html('<i class="fas fa-spinner fa-spin mr-1"></i> Generando...');
    setTimeout(() => {
        $btn.data("descargando", false).removeClass("disabled").html(origHtml);
    }, 2600);
});

$(document).on("click", '[data-target="#modalExportarDossierCompleto"]', function(e) {
    const $modal = $("#modalExportarDossierCompleto");
    if ($modal.parent()[0] !== document.body) {
        $modal.appendTo("body");
    }
});

const mobileInput = document.getElementById("filtroExpedientesInputMobile");

if (mobileInput) {
    mobileInput.addEventListener("input", function() {
        const q = this.value.trim().toLowerCase();
        document.querySelectorAll(".cube-mobile-filterable").forEach(el => {
            const txt = el.getAttribute("data-search") || "";
            el.style.display = !q || txt.includes(q) ? "" : "none";
        });
    });
}

$(document).on("click", ".btn-eliminar-trigger", function(e) {
    e.preventDefault();
    e.stopPropagation();
    const url = $(this).data("url");
    if (typeof Swal !== "undefined") {
        Swal.fire({
            title: "¿Eliminar Expediente?",
            text: "Se borrarán el registro y todos sus soportes permanentemente.",
            icon: "warning",
            showCancelButton: true,
            confirmButtonColor: "#dc2626",
            cancelButtonColor: "#64748b",
            confirmButtonText: "Sí, eliminar",
            cancelButtonText: "Cancelar"
        }).then(result => {
            if (result.isConfirmed) {
                const form = document.createElement("form");
                form.method = "POST";
                form.action = url;
                const csrf = document.createElement("input");
                csrf.type = "hidden";
                csrf.name = "csrfmiddlewaretoken";
                csrf.value = window.CSRF_TOKEN || "";
                form.appendChild(csrf);
                document.body.appendChild(form);
                form.submit();
            }
        });
    } else {
        $("#formEliminarExpediente").attr("action", url);
        $("#modalEliminarExpediente").modal("show");
    }
});

$(document).on("click", ".btn-toggle-clear-file", function(e) {
    e.preventDefault();
    const cbId = $(this).data("checkbox");
    const $cb = $("#" + cbId);
    const $card = $(this).closest(".existing-file-card");
    const $badge = $card.find(".badge-status-adjunto");
    const isChecked = $cb.prop("checked");
    $cb.prop("checked", !isChecked);
    if (!isChecked) {
        $card.css({
            "background-color": "#fef2f2",
            "border-color": "#f87171"
        });
        $card.find(".file-name-text").css("text-decoration", "line-through").addClass("text-danger");
        $badge.removeClass("badge-success").addClass("badge-danger").html('<i class="fas fa-exclamation-triangle mr-1"></i> Se eliminará al guardar');
        $(this).removeClass("btn-outline-danger").addClass("btn-secondary").html('<i class="fas fa-undo mr-1"></i> Deshacer');
    } else {
        $card.css({
            "background-color": "#ffffff",
            "border-color": "#cbd5e1"
        });
        $card.find(".file-name-text").css("text-decoration", "none").removeClass("text-danger");
        $badge.removeClass("badge-danger").addClass("badge-success").html('<i class="fas fa-check mr-1"></i> Adjunto');
        $(this).removeClass("btn-secondary").addClass("btn-outline-danger").html('<i class="fas fa-trash-alt mr-1"></i> Quitar');
    }
});

$(document).on("click", ".btn-guardar-nombre-soporte", function(e) {
    e.preventDefault();
    const soporteId = $(this).data("id");
    const $input = $("#inputNombreSoporte_" + soporteId);
    const nuevoNombre = $input.val().trim();
    if (!nuevoNombre) return;
    const $btn = $(this);
    const origHtml = $btn.html();
    $btn.prop("disabled", true).html('<i class="fas fa-spinner fa-spin"></i>');
    $.ajax({
        url: "/expediente/soporte/" + soporteId + "/renombrar/",
        type: "POST",
        data: {
            nuevo_nombre: nuevoNombre,
            csrfmiddlewaretoken: window.CSRF_TOKEN || ""
        },
        success: function(res) {
            $btn.prop("disabled", false).html('<i class="fas fa-check text-success"></i>');
            setTimeout(() => {
                $btn.html(origHtml);
            }, 1500);
        },
        error: function() {
            $btn.prop("disabled", false).html(origHtml);
            alert("Error al renombrar soporte.");
        }
    });
});

$(document).on("click", ".btn-eliminar-soporte-ajax", function(e) {
    e.preventDefault();
    const soporteId = $(this).data("id");
    const $row = $("#soporteRow_" + soporteId);
    window.asicConfirm("¿Eliminar este soporte permanentemente?", {
        titulo: "Eliminar Soporte",
        textoConfirmar: "Eliminar"
    }).then(function(ok) {
        if (!ok) return;
        $.ajax({
            url: "/expediente/soporte/" + soporteId + "/eliminar/",
            type: "POST",
            data: {
                csrfmiddlewaretoken: window.CSRF_TOKEN || ""
            },
            success: function() {
                $row.fadeOut(250, function() {
                    $(this).remove();
                });
            },
            error: function() {
                alert("Error al eliminar soporte.");
            }
        });
    });
});

$(document).on("click", ".btn-renombrar-soporte-directo", function(e) {
    e.preventDefault();
    e.stopPropagation();
    const soporteId = $(this).data("id");
    const actual = $(this).data("nombre") || "";
    window.asicPrompt("Ingrese el nuevo nombre para este soporte:", actual, {
        titulo: "Renombrar Soporte"
    }).then(function(nuevoNombre) {
        if (!nuevoNombre || !nuevoNombre.trim() || nuevoNombre === actual) return;
        $.ajax({
            url: "/expediente/soporte/" + soporteId + "/renombrar/",
            type: "POST",
            data: {
                nuevo_nombre: nuevoNombre.trim(),
                csrfmiddlewaretoken: window.CSRF_TOKEN || ""
            },
            success: function(res) {
                const nom = res.nuevo_nombre || nuevoNombre.trim();
                $("#labelImgMob_" + soporteId).text(nom);
                $("#labelDocMob_" + soporteId).text(nom);
                alert('Soporte renombrado a "' + nom + '".');
            },
            error: function(xhr) {
                const msg = xhr.responseJSON && xhr.responseJSON.error ? xhr.responseJSON.error : "Error al renombrar.";
                alert(msg);
            }
        });
    });
});

function configurarModoInputArchivoMob($input, modo) {
    if (modo === "camara") {
        $input.attr("accept", "image/*").attr("capture", "environment");
    } else if (modo === "galeria") {
        $input.attr("accept", "image/*").removeAttr("capture");
    } else {
        $input.attr("accept", "image/*,application/pdf,.pdf,.jpg,.jpeg,.png,.webp").removeAttr("capture");
    }
}

$(document).on("click", ".btn-widget-media-pick", function() {
    const modo = $(this).data("mode") || "archivo";
    const $wrap = $(this).closest(".modern-file-widget-wrap");
    const $fileInput = $wrap.find('.input-file-nuevo-soporte, input[type="file"]');
    configurarModoInputArchivoMob($fileInput, modo);
    $fileInput.trigger("click");
});

$(document).on("change", ".input-file-nuevo-soporte, .custom-file-input", function() {
    const files = this.files;
    const $label = $(this).siblings(".custom-file-label");
    const $wrap = $(this).closest(".modern-file-widget-wrap, .form-group, .file-field-wrapper-js");
    const $previewCard = $wrap.find(".live-file-preview-card");
    if (files && files.length > 0) {
        const file = files[0];
        const sizeKb = Math.max(1, Math.round(file.size / 1024));
        const sizeStr = sizeKb >= 1024 ? (sizeKb / 1024).toFixed(1) + " MB" : sizeKb + " KB";
        $label.text("" + file.name + " (" + sizeStr + ")");
        if ($previewCard.length) {
            $previewCard.find(".live-file-name").text(file.name).attr("title", file.name);
            $previewCard.find(".live-file-size").text(sizeStr);
            $previewCard.css("display", "flex").hide().fadeIn(150);
        }
    } else {
        $label.text("Seleccionar archivo...");
        if ($previewCard.length) {
            $previewCard.hide();
        }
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

const editNewFilesMap = {};

function sincronizarArchivosNuevosEdicion($box, formId) {
    const lista = editNewFilesMap[formId] || [];
    const dt = new DataTransfer;
    const $preview = $box.find(".edit-new-files-preview");
    $preview.empty();
    lista.forEach((file, idx) => {
        dt.items.add(file);
        const isPdf = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
        const icon = isPdf ? "fa-file-pdf text-danger" : "fa-file-image text-primary";
        const sizeKb = Math.max(1, Math.round(file.size / 1024));
        const sizeStr = sizeKb >= 1024 ? (sizeKb / 1024).toFixed(1) + " MB" : sizeKb + " KB";
        $preview.append(`\n        <div class="edit-new-file-chip">\n          <div class="d-flex align-items-center text-truncate mr-2" style="gap: 8px;">\n            <i class="fas ${icon}"></i>\n            <span class="text-truncate">${file.name}</span>\n            <small class="text-muted flex-shrink-0">(${sizeStr})</small>\n          </div>\n          <button type="button" class="btn-quitar-edit-new-file" data-form-id="${formId}" data-idx="${idx}" title="Quitar">\n            <i class="fas fa-times"></i>\n          </button>\n        </div>\n      `);
    });
    const $finalInput = $box.find(".input-edit-archivos-nuevos");
    if ($finalInput.length) {
        $finalInput[0].files = dt.files;
    }
}

$(document).on("click", ".btn-edit-media-pick", function() {
    const modo = $(this).data("mode") || "archivo";
    const $box = $(this).closest(".edit-media-upload-box");
    const $tempInput = $box.find(".temp-edit-file-input");
    configurarModoInputArchivoMob($tempInput, modo);
    $tempInput.trigger("click");
});

$(document).on("change", ".temp-edit-file-input", function(e) {
    const files = e.target.files;
    if (!files || !files.length) return;
    const $box = $(this).closest(".edit-media-upload-box");
    const formId = $(this).closest("form").attr("id") || "default_edit";
    if (!editNewFilesMap[formId]) editNewFilesMap[formId] = [];
    Array.from(files).forEach(f => editNewFilesMap[formId].push(f));
    sincronizarArchivosNuevosEdicion($box, formId);
    $(this).val("");
});

$(document).on("click", ".btn-quitar-edit-new-file", function() {
    const formId = $(this).data("form-id");
    const idx = parseInt($(this).data("idx"), 10);
    const $box = $(this).closest(".edit-media-upload-box");
    if (editNewFilesMap[formId]) {
        editNewFilesMap[formId].splice(idx, 1);
        sincronizarArchivosNuevosEdicion($box, formId);
    }
});

$(document).on("change", ".toggle-banco-trigger, .toggle-parentesco-trigger", function() {
    var clase = $(this).hasClass("toggle-banco-trigger") ? ".input-banco-otro" : ".input-parentesco-otro";
    var $otro = $(this).closest("form").find(clase);
    if ($(this).val() === "otro") $otro.prop("disabled", false).focus(); else $otro.prop("disabled", true).val("");
});

function mostrarErrorValidacion($field, resultado) {
    var $parent = $field.closest(".mb-2, .mb-3, .form-group, .col-12");
    if ($parent.length === 0) {
        $parent = $field.parent();
    }
    var $msg = $parent.find(".validacion-ve-msg");
    if ($msg.length === 0) {
        $msg = $('<div class="validacion-ve-msg text-danger small mt-1 font-weight-bold"></div>');
        $field.after($msg);
    }
    if (!resultado.valido) {
        $msg.html('<i class="fas fa-exclamation-circle mr-1"></i> ' + resultado.mensaje).show();
        $field.addClass("is-invalid").css("border-color", "#dc3545");
    } else {
        $msg.text("").hide();
        $field.removeClass("is-invalid").css("border-color", "");
    }
}

$(document).on("input", 'form[id^="formMobileEditarExp_"] .input-numeric, .vista-mobile-edicion .input-numeric', function() {
    let valor = this.value.replace(/[^0-9]/g, "");
    const maxLen = $(this).attr("maxlength");
    if (maxLen && valor.length > parseInt(maxLen, 10)) {
        valor = valor.substring(0, parseInt(maxLen, 10));
    }
    this.value = valor;
});

$(document).on("input", 'form[id^="formMobileEditarExp_"] .input-letters-only, .vista-mobile-edicion .input-letters-only', function() {
    let valor = this.value.replace(/[^a-zA-ZáéíóúÁÉÍÓÚñÑüÜ\s]/g, "");
    const maxLen = $(this).attr("maxlength");
    if (maxLen && valor.length > parseInt(maxLen, 10)) {
        valor = valor.substring(0, parseInt(maxLen, 10));
    }
    this.value = valor;
});

$(document).on("change", 'form[id^="formMobileEditarExp_"] .select-tipo-doc, .vista-mobile-edicion .select-tipo-doc', function() {
    const $card = $(this).closest("form, .modal-content, .p-2");
    const $numInput = $card.find(".input-doc-identidad");
    const tipo = $(this).val();
    mostrarErrorValidacion($numInput, {
        valido: true,
        mensaje: ""
    });
    if (tipo === "cedula") {
        $numInput.attr("placeholder", "Cédula (6 a 9 dígitos numéricos)").attr("maxlength", "9");
        $numInput.addClass("input-numeric");
        $numInput.val($numInput.val().replace(/[^0-9]/g, "").substring(0, 9));
    } else if (tipo === "rif") {
        $numInput.attr("placeholder", "Ej: V-12345678-0 o J-12345678-0").attr("maxlength", "12");
        $numInput.removeClass("input-numeric");
    } else if (tipo === "pasaporte") {
        $numInput.attr("placeholder", "2 letras + 7 dígitos. Ej: AA1234567").attr("maxlength", "15");
        $numInput.removeClass("input-numeric");
    } else {
        $numInput.attr("placeholder", "Cédula, RIF o Pasaporte").attr("maxlength", "20");
    }
});

$(document).on("input blur", 'form[id^="formMobileEditarExp_"] .input-doc-identidad, .vista-mobile-edicion .input-doc-identidad', function() {
    const $input = $(this);
    const valor = $input.val();
    if (!valor || !valor.trim()) {
        mostrarErrorValidacion($input, {
            valido: true,
            mensaje: ""
        });
        return;
    }
    const $card = $input.closest("form, .modal-content, .p-2");
    const $tipoSelect = $card.find(".select-tipo-doc");
    const tipo = $tipoSelect.val();
    var resultado = {
        valido: true,
        mensaje: ""
    };
    if (tipo === "rif") {
        resultado = validarRIF(valor);
    } else if (tipo === "pasaporte") {
        resultado = validarPasaporte(valor);
    } else if (tipo === "cedula") {
        var valLimpio = valor.trim();
        if (!/^[0-9]{6,9}$/.test(valLimpio)) {
            resultado = {
                valido: false,
                mensaje: "La cédula debe contener entre 6 y 9 dígitos numéricos."
            };
        }
    }
    mostrarErrorValidacion($input, resultado);
});

$(document).on("change", 'form[id^="formMobileEditarExp_"] input[name*="fecha_inicio"], form[id^="formMobileEditarExp_"] input[name*="fecha_fin"]', function() {
    const $card = $(this).closest("form, .modal-content, .p-2");
    const $ini = $card.find('input[name*="fecha_inicio"]');
    const $fin = $card.find('input[name*="fecha_fin"]');
    if ($ini.length && $fin.length && $ini.val() && $fin.val()) {
        var resFechas = validarRangoFechas($ini.val(), $fin.val());
        mostrarErrorValidacion($fin, resFechas);
    }
});

$(document).on("input blur", 'form[id^="formMobileEditarExp_"] input[name*="numero_inscripcion"]', function() {
    var valor = $(this).val();
    if (valor && valor.trim()) {
        mostrarErrorValidacion($(this), validarNumeroMilitar(valor));
    } else {
        mostrarErrorValidacion($(this), {
            valido: true,
            mensaje: ""
        });
    }
});

$(document).on("submit", 'form[id^="formMobileEditarExp_"]', function(e) {
    const $form = $(this);
    let errorMsg = null;
    let $errorField = null;
    $form.find('input[type="date"]').each(function() {
        const val = $(this).val();
        const min = $(this).attr("min");
        const max = $(this).attr("max");
        if (val) {
            if (min && val < min) {
                errorMsg = "La fecha no puede ser anterior a " + min + ".";
                $errorField = $(this);
                return false;
            }
            if (max && val > max) {
                errorMsg = "La fecha no puede ser posterior a " + max + ".";
                $errorField = $(this);
                return false;
            }
        }
    });
    if (!errorMsg) {
        const $ini = $form.find('input[name*="fecha_inicio"]');
        const $fin = $form.find('input[name*="fecha_fin"]');
        if ($ini.length && $fin.length && $ini.val() && $fin.val()) {
            const resFechas = validarRangoFechas($ini.val(), $fin.val());
            if (!resFechas.valido) {
                errorMsg = resFechas.mensaje;
                $errorField = $fin;
            }
        }
    }
    if (!errorMsg) {
        const $numInput = $form.find(".input-doc-identidad");
        if ($numInput.length && $numInput.val()) {
            const $tipoSelect = $form.find(".select-tipo-doc");
            const tipo = $tipoSelect.val();
            const val = $numInput.val().trim();
            let resDoc = {
                valido: true,
                mensaje: ""
            };
            if (tipo === "rif") resDoc = validarRIF(val); else if (tipo === "pasaporte") resDoc = validarPasaporte(val); else if (tipo === "cedula" && !/^[0-9]{6,9}$/.test(val)) {
                resDoc = {
                    valido: false,
                    mensaje: "La cédula debe contener entre 6 y 9 dígitos numéricos."
                };
            }
            if (!resDoc.valido) {
                errorMsg = resDoc.mensaje;
                $errorField = $numInput;
                mostrarErrorValidacion($numInput, resDoc);
            }
        }
    }
    if (!errorMsg) {
        const $visibleError = $form.find(".validacion-ve-msg:visible").first();
        if ($visibleError.length && $visibleError.text().trim()) {
            errorMsg = $visibleError.text().trim();
            $errorField = $visibleError.prev("input, select");
        }
    }
    if (errorMsg) {
        e.preventDefault();
        if ($errorField && $errorField.length) {
            $errorField.focus();
        }
        if (typeof Swal !== "undefined") {
            Swal.fire({
                icon: "warning",
                title: "Dato Inválido",
                text: errorMsg,
                confirmButtonColor: "#2563eb"
            });
        } else {
            alert(errorMsg);
        }
        return false;
    }
});

$(document).on("click", ".btn-descarga-reactor-mobile", function(e) {
    e.preventDefault();
    e.stopPropagation();
    const urlDescarga = $(this).attr("href");
    const nombreDoc = $(this).data("nombre") || "archivo";
    if (!urlDescarga || urlDescarga === "#") return;
    if (window.ASICNativo) {
        window.location.href = urlDescarga;
        return;
    }
    fetch(urlDescarga).then(res => {
        if (!res.ok) throw new Error("Error al descargar archivo.");
        return res.blob();
    }).then(blob => {
        const blobUrl = window.URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = blobUrl;
        link.download = nombreDoc;
        link.style.display = "none";
        document.body.appendChild(link);
        link.click();
        setTimeout(() => {
            document.body.removeChild(link);
            window.URL.revokeObjectURL(blobUrl);
        }, 1e3);
    }).catch(err => {
        const link = document.createElement("a");
        link.href = urlDescarga;
        link.download = nombreDoc;
        link.target = "_blank";
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    });
});

if (window.EXPEDIENTE_ABRIR_ID) {
    const mobAbrirId = window.EXPEDIENTE_ABRIR_ID;
    const $mobModal = $("#modalMobileDedicado_" + mobAbrirId);
    if ($mobModal.length) {
        $mobModal.modal("show");
        if (window.EXPEDIENTE_MODO_EDICION_ID) {
            $("#btnToggleMobileEdit_" + mobAbrirId).trigger("click");
        }
    }
}

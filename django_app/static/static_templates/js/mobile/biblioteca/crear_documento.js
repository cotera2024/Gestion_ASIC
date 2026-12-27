(function () {
    "use strict";

    function inicializarEditorMovil() {
        var editorOverlay = document.getElementById("editor-loader-overlay");
        var editorOverlayText = document.getElementById("editor-loader-text");
        function ocultarLoaderEditor() {
            if (editorOverlay) editorOverlay.style.display = "none";
            var ta = document.getElementById("editor-final");
            if (ta) ta.style.visibility = "visible";
        }
        function mostrarLoaderEditor(texto) {
            if (editorOverlayText && texto) editorOverlayText.textContent = texto;
            if (editorOverlay) editorOverlay.style.display = "flex";
        }
        var timerFallbackEditor = setTimeout(ocultarLoaderEditor, 6000);

        if (typeof tinymce !== "undefined" && tinymce) {
            try {
                tinymce.remove("#editor-final");
            } catch (e) {

            }

            tinymce.init({
                selector: "#editor-final",
                language: "es",
                theme: "silver",
                menubar: false,
                statusbar: false,
                height: "calc(100vh - 210px)",
                min_height: 380,
                mobile: {
                    theme: "silver",
                    toolbar_mode: "wrap",
                },
                plugins: "advlist autolink lists link image table help wordcount paste hr",
                toolbar_mode: "wrap",
                toolbar:
                    "undo redo | bold italic underline forecolor | alignleft aligncenter alignright | bullist numlist | table link image | hr removeformat",
                content_style: `
                    body {
                        font-family: 'Poppins', -apple-system, sans-serif;
                        font-size: 15px;
                        line-height: 1.6;
                        padding: 14px;
                        color: #1e293b;
                        background-color: #ffffff;
                        box-sizing: border-box;
                    }
                    img { max-width: 100%; height: auto; border-radius: 8px; }
                    table { width: 100% !important; border-collapse: collapse; }
                    th, td { border: 1px solid #cbd5e1; padding: 6px 8px; }
                `,
                automatic_uploads: true,
                images_upload_handler: function (blobInfo, success, failure) {
                    var token =
                        window.CSRF_TOKEN ||
                        (document.querySelector('meta[name="csrf-token"]') &&
                            document.querySelector('meta[name="csrf-token"]').getAttribute("content")) ||
                        (document.querySelector('[name="csrfmiddlewaretoken"]') &&
                            document.querySelector('[name="csrfmiddlewaretoken"]').value) ||
                        "";
                    var archivoOriginal = new File([blobInfo.blob()], blobInfo.filename() || "imagen.png", {
                        type: blobInfo.blob().type || "image/png",
                    });
                    var promesaOpt =
                        window.ASICResourceGuard && typeof window.ASICResourceGuard.optimizarImagen === "function"
                            ? window.ASICResourceGuard.optimizarImagen(archivoOriginal, {
                                  maxDimension: 1280,
                                  preferirModerno: false,
                                  maxMB: 10,
                              })
                            : Promise.resolve(archivoOriginal);

                    promesaOpt
                        .then(function (archivoFinal) {
                            var datos = new FormData();
                            datos.append("file", archivoFinal, archivoFinal.name || "imagen.jpg");
                            return fetch("/tinymce/upload/", {
                                method: "POST",
                                body: datos,
                                credentials: "same-origin",
                                headers: { "X-CSRFToken": token },
                            });
                        })
                        .then(function (r) {
                            return r.json().then(function (d) {
                                return { ok: r.ok, data: d };
                            });
                        })
                        .then(function (res) {
                            if (res.ok && res.data && res.data.location) success(res.data.location);
                            else failure((res.data && res.data.error) || "No se pudo subir la imagen.");
                        })
                        .catch(function (err) {
                            failure((err && err.message) || "No se pudo subir la imagen.");
                        });
                },
                setup: function (editor) {
                    editor.on("init", function () {
                        clearTimeout(timerFallbackEditor);
                        ocultarLoaderEditor();
                    });
                    editor.on("change", function () {
                        editor.save();
                    });
                },
            });
        }

        var radioEditable = document.getElementById("m_formatoEditable");
        var radioPdf = document.getElementById("m_formatoPdf");
        var avisoEditable = document.getElementById("m_avisoFormatoEditable");
        var avisoPdf = document.getElementById("m_avisoFormatoPdf");

        function actualizarAvisosFormatoMovil() {
            if (radioPdf && radioPdf.checked) {
                if (avisoPdf) avisoPdf.classList.remove("d-none");
                if (avisoEditable) avisoEditable.classList.add("d-none");
            } else {
                if (avisoPdf) avisoPdf.classList.add("d-none");
                if (avisoEditable) avisoEditable.classList.remove("d-none");
            }
        }

        if (radioEditable) radioEditable.addEventListener("change", actualizarAvisosFormatoMovil);
        if (radioPdf) radioPdf.addEventListener("change", actualizarAvisosFormatoMovil);

        var fileInput = document.getElementById("inputImportarArchivo");
        var faseDrop = document.getElementById("faseDropzoneImportar");
        var faseVerif = document.getElementById("faseVerificandoImportar");
        var faseDatos = document.getElementById("faseDatosImportar");
        var accionesFin = document.getElementById("accionesFinalesImportar");
        var btnCancelar = document.getElementById("btnCancelarImportar");
        var formImportar = document.getElementById("formImportarDocumento");

        var formatosPermitidos = [".pdf", ".docx", ".txt", ".png", ".jpg", ".jpeg", ".webp"];
        var maxTamanoBytes = 25 * 1024 * 1024;

        function actualizarAvisoSegunFormato(nombreArchivo) {
            var nombre = (nombreArchivo || "").toLowerCase();
            var avisoPdf = document.getElementById("avisoImportacionPdf");
            var avisoWord = document.getElementById("avisoImportacionEditable");
            var avisoImg = document.getElementById("avisoImportacionImagen");

            if (avisoPdf) {
                avisoPdf.style.setProperty("display", "none", "important");
                avisoPdf.classList.add("d-none");
            }
            if (avisoWord) {
                avisoWord.style.setProperty("display", "none", "important");
                avisoWord.classList.add("d-none");
            }
            if (avisoImg) {
                avisoImg.style.setProperty("display", "none", "important");
                avisoImg.classList.add("d-none");
            }

            if (!nombre) return;

            if (nombre.endsWith(".pdf")) {
                if (avisoPdf) {
                    avisoPdf.style.setProperty("display", "flex", "important");
                    avisoPdf.classList.remove("d-none");
                }
            } else if (nombre.endsWith(".docx") || nombre.endsWith(".txt")) {
                if (avisoWord) {
                    avisoWord.style.setProperty("display", "flex", "important");
                    avisoWord.classList.remove("d-none");
                }
            } else if (nombre.endsWith(".jpg") || nombre.endsWith(".jpeg") || nombre.endsWith(".png") || nombre.endsWith(".webp")) {
                if (avisoImg) {
                    avisoImg.style.setProperty("display", "flex", "important");
                    avisoImg.classList.remove("d-none");
                }
            }
        }

        window.reiniciarImportador = function () {
            if (fileInput) fileInput.value = "";
            if (faseDrop) faseDrop.classList.remove("d-none");
            if (faseVerif) faseVerif.classList.add("d-none");
            if (faseDatos) faseDatos.classList.add("d-none");
            if (accionesFin) accionesFin.classList.add("d-none");
            if (btnCancelar) btnCancelar.classList.remove("d-none");
            var bar = document.getElementById("barraProgresoImportar");
            if (bar) bar.style.width = "0%";

            actualizarAvisoSegunFormato("");
        };

        if (fileInput) {
            fileInput.addEventListener("change", function () {
                if (fileInput.files && fileInput.files.length > 0) {
                    procesarArchivoImportar(fileInput.files[0]);
                }
            });
        }

        function procesarArchivoImportar(file) {
            if (!file) return;

            if (file.size > maxTamanoBytes) {
                alert("El archivo supera el límite permitido de 25 MB.");
                window.reiniciarImportador();
                return;
            }

            var nombre = file.name.toLowerCase();
            var valida = formatosPermitidos.some(function (ext) {
                return nombre.endsWith(ext);
            });

            if (!valida) {
                alert("Formato no soportado. Seleccione PDF, DOCX, TXT o imagen.");
                window.reiniciarImportador();
                return;
            }

            var icono = document.getElementById("iconoTipoArchivo");
            if (icono) {
                if (nombre.endsWith(".pdf")) icono.className = "fas fa-file-pdf fa-2x text-danger";
                else if (nombre.endsWith(".doc") || nombre.endsWith(".docx"))
                    icono.className = "fas fa-file-word fa-2x text-primary";
                else if (nombre.endsWith(".txt")) icono.className = "fas fa-file-alt fa-2x text-secondary";
                else icono.className = "fas fa-file-image fa-2x text-info";
            }

            var lblNombre = document.getElementById("nombreArchivoVerificando");
            var lblTam = document.getElementById("tamanoArchivoVerificando");
            var resumenNombre = document.getElementById("resumenNombreArchivo");
            var tamanoMB = (file.size / (1024 * 1024)).toFixed(2) + " MB";

            if (lblNombre) lblNombre.innerText = file.name;
            if (lblTam) lblTam.innerText = tamanoMB;
            if (resumenNombre) resumenNombre.innerText = file.name;

            faseDrop.classList.add("d-none");
            if (faseVerif) faseVerif.classList.add("d-none");
            faseDatos.classList.remove("d-none");
            accionesFin.classList.remove("d-none");

            actualizarAvisoSegunFormato(file.name);

            var inputTitulo = document.getElementById("inputTituloImportar");
            if (inputTitulo) {
                var baseNombre = file.name.substring(0, file.name.lastIndexOf(".")) || file.name;
                var tituloLimpio = baseNombre.replace(/[-_]/g, " ").trim();
                inputTitulo.value = tituloLimpio.charAt(0).toUpperCase() + tituloLimpio.slice(1);
            }
        }

        var modalImportar = document.getElementById("modalImportarDocumento");
        if (modalImportar && typeof $ !== "undefined") {
            $(modalImportar).on("hidden.bs.modal", function () {
                window.reiniciarImportador();
                var btn = document.getElementById("btnConfirmarImportar");
                if (btn) {
                    btn.disabled = false;
                    btn.innerHTML = '<i class="fas fa-save mr-1"></i> Guardar';
                }
            });
        }

        var formApp = document.getElementById("form-app");
        if (formApp) {
            formApp.addEventListener("submit", function (e) {
                if (typeof tinymce !== "undefined" && tinymce) tinymce.triggerSave();
                var taContenido = document.getElementById("editor-final");
                var largoContenido = taContenido && taContenido.value ? taContenido.value.length : 0;
                if (largoContenido > 200000) {
                    e.preventDefault();
                    e.stopImmediatePropagation();
                    if (typeof $ !== "undefined") $("#modalGuardar").modal("hide");
                    var msgLimite =
                        "El contenido del documento supera el límite permitido de 200.000 caracteres (tiene " +
                        largoContenido.toLocaleString("es-VE") +
                        "). Reduce el texto o impórtalo directamente como archivo PDF sellado (hasta 25 MB).";
                    if (typeof Swal !== "undefined") {
                        Swal.fire({ title: "Documento demasiado extenso", text: msgLimite, icon: "warning", confirmButtonText: "Entendido" });
                    } else if (typeof window.mostrarAviso === "function") {
                        window.mostrarAviso(msgLimite, "warning", "Documento demasiado extenso");
                    } else {
                        alert(msgLimite);
                    }
                    return false;
                }
                var tieneAdjunto = false;
                formApp.querySelectorAll('input[type="file"]').forEach(function (inp) {
                    if (inp.files && inp.files.length > 0) tieneAdjunto = true;
                });
                if (!tieneAdjunto) {
                    var esPdf = radioPdf && radioPdf.checked;
                    if (typeof $ !== "undefined") $("#modalGuardar").modal("hide");
                    mostrarLoaderEditor(esPdf ? "Generando PDF y guardando documento..." : "Guardando documento...");
                    var btnGuardar = formApp.querySelector('button[type="submit"]');
                    if (btnGuardar) {
                        btnGuardar.disabled = true;
                        btnGuardar.innerHTML = '<i class="fas fa-spinner fa-spin mr-2"></i> GUARDANDO...';
                    }
                }
            });
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", inicializarEditorMovil);
    } else {
        inicializarEditorMovil();
    }
})();

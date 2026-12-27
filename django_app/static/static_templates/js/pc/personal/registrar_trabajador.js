document.addEventListener("DOMContentLoaded", function() {
    const formElement = document.getElementById("trabajadorForm") || document.querySelector("form");
    if (!formElement) return;

    const elNac = document.getElementById("id_fecha_nacimiento");
    const elIng = document.getElementById("id_fecha_ingreso");
    const elEdad = document.getElementById("id_edad");
    const elEdadShow = document.getElementById("edad_mostrar");
    const elAnos = document.getElementById("id_años_servicio");
    const elAnosShow = document.getElementById("anos_mostrar");
    const errNac = document.getElementById("error_fecha_nacimiento");
    const errIng = document.getElementById("error_fecha_ingreso");

    const gradosCargos = window.GRADOS_CARGOS || {};
    const funcionesValidas = window.FUNCIONES_VALIDAS || {};
    const elGrado = document.getElementById("id_grado_instruccion");
    const elCargo = document.getElementById("id_cargo");
    const elFunc = document.getElementById("id_funciones");
    const selGrado = window.SEL_GRADO || "";
    const selCargo = window.SEL_CARGO || "";
    const selFunc = window.SEL_FUNC || "";
    const trabajadorId = String(window.TRABAJADOR_ID || "").trim();
    const formTieneErrores = Boolean(window.FORM_TIENE_ERRORES);
    const urlVerificarCampo = window.URL_VERIFICAR_CAMPO || "/api/trabajadores/verificar-campo/";

    const ESTATUS_CON_MOTIVO = ["egresado", "suspendido", "reposo", "incapacitado", "fallecido"];
    const duplicadosActivos = { cedula: false, codigo: false };
    let enviandoFormulario = false;

    function hayCatalogosConfigurados() {
        const tieneGrados = elGrado && elGrado.options.length > 1;
        const tieneCargos = Object.keys(gradosCargos).some(k => Array.isArray(gradosCargos[k]) && gradosCargos[k].length > 0);
        const tieneFunciones = Object.keys(funcionesValidas).some(k => Array.isArray(funcionesValidas[k]) && funcionesValidas[k].length > 0);
        return tieneGrados && tieneCargos && tieneFunciones;
    }

    function parseDate(val) {
        if (!val) return null;
        const d = new Date(val + "T00:00:00");
        return isNaN(d.getTime()) ? null : d;
    }

    function calcFechas() {
        const dateNac = parseDate(elNac ? elNac.value : null);
        const dateIng = parseDate(elIng ? elIng.value : null);
        const hoy = new Date();

        if (errNac) errNac.style.display = "none";
        if (dateNac) {
            let edad = hoy.getFullYear() - dateNac.getFullYear();
            const m = hoy.getMonth() - dateNac.getMonth();
            if (m < 0 || (m === 0 && hoy.getDate() < dateNac.getDate())) edad--;

            if (edad < 18 || edad > 120) {
                if (errNac) {
                    errNac.textContent = "La edad debe estar entre 18 y 120 años.";
                    errNac.style.display = "block";
                }
                if (elEdadShow) elEdadShow.value = "Error";
                if (elEdad) elEdad.value = "";
            } else {
                if (elEdad) elEdad.value = edad;
                if (elEdadShow) elEdadShow.value = edad;
            }
        } else {
            if (elEdad && elEdad.value) {
                if (elEdadShow) elEdadShow.value = elEdad.value;
            } else if (elEdadShow && elEdadShow.value && elEdadShow.value !== "Error") {
                if (elEdad) elEdad.value = elEdadShow.value;
            } else if (elEdadShow) {
                elEdadShow.value = "";
            }
        }

        if (errIng) errIng.style.display = "none";
        if (dateIng) {
            if (dateNac) {
                const minDate = new Date(dateNac);
                minDate.setFullYear(dateNac.getFullYear() + 18);
                if (dateIng < minDate) {
                    if (errIng) {
                        errIng.textContent = "Ingreso inválido (era menor de edad al ingresar).";
                        errIng.style.display = "block";
                    }
                    if (elAnosShow) elAnosShow.value = "Error";
                    if (elAnos) elAnos.value = "";
                    return;
                }
            }

            let anos = hoy.getFullYear() - dateIng.getFullYear();
            const m = hoy.getMonth() - dateIng.getMonth();
            if (m < 0 || (m === 0 && hoy.getDate() < dateIng.getDate())) anos--;

            if (anos < 0) {
                if (errIng) {
                    errIng.textContent = "La fecha de ingreso no puede ser futura.";
                    errIng.style.display = "block";
                }
                if (elAnosShow) elAnosShow.value = "Error";
                if (elAnos) elAnos.value = "";
            } else {
                if (elAnos) elAnos.value = anos;
                if (elAnosShow) elAnosShow.value = anos;
            }
        } else {
            if (elAnos && elAnos.value) {
                if (elAnosShow) elAnosShow.value = elAnos.value;
            } else if (elAnosShow && elAnosShow.value && elAnosShow.value !== "Error") {
                if (elAnos) elAnos.value = elAnosShow.value;
            } else if (elAnosShow) {
                elAnosShow.value = "";
            }
        }
    }

    if (elEdad && elEdad.value && elEdadShow && !elEdadShow.value) elEdadShow.value = elEdad.value;
    if (elAnos && elAnos.value && elAnosShow && !elAnosShow.value) elAnosShow.value = elAnos.value;
    if (elNac) {
        elNac.addEventListener("input", calcFechas);
        elNac.addEventListener("change", calcFechas);
    }
    if (elIng) {
        elIng.addEventListener("input", calcFechas);
        elIng.addEventListener("change", calcFechas);
    }
    calcFechas();

    function cargarCargos(idGrado, valorObjetivo) {
        if (!elCargo) return;
        elCargo.innerHTML = '<option value="">---------</option>';
        elCargo.disabled = !idGrado;

        const errCargo = document.getElementById("error_cargo");
        const lista = gradosCargos[idGrado] || gradosCargos[String(idGrado)];
        if (lista && lista.length > 0) {
            if (errCargo) errCargo.style.display = "none";
            lista.forEach(item => {
                const opt = new Option(item.nombre, item.id);
                if (valorObjetivo && String(item.id) === String(valorObjetivo)) opt.selected = true;
                elCargo.appendChild(opt);
            });
        } else if (idGrado && errCargo) {
            errCargo.textContent = "Este grado no posee cargos asociados.";
            errCargo.style.display = "block";
        } else if (errCargo) {
            errCargo.style.display = "none";
        }
        if (!valorObjetivo) cargarFunciones(null, "");
    }

    function cargarFunciones(idCargo, valorObjetivo) {
        if (!elFunc) return;
        elFunc.innerHTML = '<option value="">---------</option>';
        elFunc.disabled = !idCargo;

        const errFunc = document.getElementById("error_funciones");
        const lista = funcionesValidas[idCargo] || funcionesValidas[String(idCargo)];
        if (lista && lista.length > 0) {
            if (errFunc) errFunc.style.display = "none";
            lista.forEach(item => {
                const opt = new Option(item.descripcion, item.id);
                if (valorObjetivo && String(item.id) === String(valorObjetivo)) opt.selected = true;
                elFunc.appendChild(opt);
            });
        } else if (idCargo && errFunc) {
            errFunc.textContent = "Este cargo no posee funciones asociadas.";
            errFunc.style.display = "block";
        } else if (errFunc) {
            errFunc.style.display = "none";
        }
    }

    function sincronizarCascadaCatalogos(gradoObjetivo, cargoObjetivo, funcObjetivo) {
        if (!elGrado) return;
        if (gradoObjetivo && !elGrado.value) elGrado.value = gradoObjetivo;
        if (elGrado.value) {
            const cargoDeseado = cargoObjetivo || (elCargo ? elCargo.value : "");
            cargarCargos(elGrado.value, cargoDeseado);
            const cargoActual = elCargo ? elCargo.value : "";
            if (cargoActual) {
                cargarFunciones(cargoActual, funcObjetivo || "");
            } else {
                cargarFunciones(null, "");
            }
        } else {
            cargarCargos(null, "");
            cargarFunciones(null, "");
        }
    }

    if (elGrado) {
        elGrado.addEventListener("change", function() { cargarCargos(this.value, ""); });
    }
    if (elCargo) {
        elCargo.addEventListener("change", function() { cargarFunciones(this.value, ""); });
    }
    sincronizarCascadaCatalogos(selGrado, selCargo, selFunc);

    const elSexo = document.getElementById("id_sexo");
    const iconSexo = document.getElementById("sexo_icon");
    const elEstatus = document.getElementById("id_estatus");
    const iconEstatus = document.getElementById("estatus_icon");
    const divMotivo = document.getElementById("grupo_motivo_egreso");

    function updateIcons() {
        if (elSexo && iconSexo && elSexo.selectedIndex >= 0) {
            const txt = elSexo.options[elSexo.selectedIndex].text.toLowerCase();
            if (txt.includes("fem") || txt === "f") iconSexo.innerHTML = '<i class="fas fa-venus text-danger"></i>';
            else if (txt.includes("masc") || txt === "m") iconSexo.innerHTML = '<i class="fas fa-mars text-primary"></i>';
            else iconSexo.innerHTML = '<i class="fas fa-genderless"></i>';
        }
        if (elEstatus && iconEstatus && elEstatus.selectedIndex >= 0) {
            const txt = elEstatus.options[elEstatus.selectedIndex].text.toLowerCase();
            if (txt.includes("activo")) iconEstatus.innerHTML = '<i class="fas fa-check-circle text-success"></i>';
            else if (txt.includes("reposo")) iconEstatus.innerHTML = '<i class="fas fa-procedures text-warning"></i>';
            else if (txt.includes("suspendido")) iconEstatus.innerHTML = '<i class="fas fa-ban text-danger"></i>';
            else if (txt.includes("egresado")) iconEstatus.innerHTML = '<i class="fas fa-door-open text-secondary"></i>';
            else iconEstatus.innerHTML = '<i class="fas fa-circle text-muted"></i>';

            if (divMotivo) {
                const labelMotivo = divMotivo.querySelector("label");
                const inputMotivo = divMotivo.querySelector("textarea, input");
                const estVal = (elEstatus.value || "").toLowerCase();
                let configMotivo = null;

                if (estVal === "egresado" || txt.includes("egresad")) {
                    configMotivo = { label: "Motivo de Egreso:", placeholder: "Ej. Renuncia, Traslado, Despido..." };
                } else if (estVal === "suspendido" || txt.includes("suspend")) {
                    configMotivo = { label: "Motivo de Suspensión:", placeholder: "Ej. Falta injustificada, Procedimiento disciplinario..." };
                } else if (estVal === "reposo" || txt.includes("reposo")) {
                    configMotivo = { label: "Motivo de Reposo:", placeholder: "Ej. Reposo prenatal, Afección de salud..." };
                } else if (estVal === "incapacitado" || txt.includes("incapacit")) {
                    configMotivo = { label: "Motivo de Incapacidad:", placeholder: "Ej. Accidente laboral, Discapacidad médica..." };
                } else if (estVal === "fallecido" || txt.includes("fallecid")) {
                    configMotivo = { label: "Motivo de Deceso:", placeholder: "Ej. Causa natural, Accidente..." };
                }

                if (configMotivo) {
                    divMotivo.style.display = "block";
                    if (labelMotivo) labelMotivo.textContent = configMotivo.label;
                    if (inputMotivo) inputMotivo.placeholder = configMotivo.placeholder;
                } else {
                    divMotivo.style.display = "none";
                }
            }
        }
    }

    if (elSexo) elSexo.addEventListener("change", updateIcons);
    if (elEstatus) elEstatus.addEventListener("change", updateIcons);
    updateIcons();

    const selCodTel = document.getElementById("codigo_telefono");
    const inpNumTel = document.getElementById("numero_telefono");
    const hidTel = document.getElementById("telefono");

    function initTel() {
        if (!selCodTel || !inpNumTel || !hidTel) return;
        const telVal = (hidTel.value || "").trim();
        if (telVal && telVal !== "-" && telVal !== "none" && telVal.length >= 4) {
            const prefix = telVal.substring(0, 4);
            const num = telVal.substring(4);
            for (let i = 0; i < selCodTel.options.length; i++) {
                if (selCodTel.options[i].value === prefix) {
                    selCodTel.selectedIndex = i;
                    inpNumTel.value = num;
                    inpNumTel.disabled = false;
                    return;
                }
            }
        } else if (telVal === "-" || telVal === "none") {
            selCodTel.value = "none";
            inpNumTel.value = "";
            inpNumTel.disabled = true;
        }
    }

    function updateTel() {
        if (!selCodTel || !inpNumTel) return;
        if (selCodTel.value === "none" || !selCodTel.value) {
            inpNumTel.value = "";
            inpNumTel.disabled = true;
            if (hidTel) hidTel.value = selCodTel.value === "none" ? "-" : "";
        } else {
            inpNumTel.disabled = false;
            inpNumTel.value = inpNumTel.value.replace(/\D/g, "").substring(0, 7);
            if (hidTel) hidTel.value = selCodTel.value + inpNumTel.value;
        }
        const errTel = document.getElementById("error_telefono");
        if (errTel) errTel.style.display = "none";
    }

    if (selCodTel) selCodTel.addEventListener("change", updateTel);
    if (inpNumTel) inpNumTel.addEventListener("input", updateTel);
    initTel();

    document.querySelectorAll(".numeric-only").forEach(i => {
        i.addEventListener("input", function() {
            this.value = this.value.replace(/[^0-9]/g, "");
        });
    });

    const elNombres = document.getElementById("id_nombres");
    const elApellidos = document.getElementById("id_apellidos");
    const elCedula = document.getElementById("id_cedula");
    const elCodigo = document.getElementById("id_codigo");
    const elCorreo = document.getElementById("id_correo");
    const elDireccion = document.getElementById("id_direccion");
    const elCentroVotacion = document.getElementById("id_centro_votacion");
    const elUbicacionFisica = document.getElementById("id_ubicacion_fisica");
    const elMotivoEgreso = document.getElementById("id_motivo_egreso");

    function bloquearNoLetras(e) {
        if (e.ctrlKey || e.altKey || e.metaKey || e.key.length > 1) return;
        if (!/^[A-Za-zÁÉÍÓÚáéíóúÑñÜü ]$/.test(e.key)) e.preventDefault();
    }

    function limpiarTextoNombre() {
        this.value = this.value.replace(/[^A-Za-zÁÉÍÓÚáéíóúÑñÜü ]/g, "").substring(0, 50);
    }

    if (elNombres) {
        elNombres.addEventListener("keypress", bloquearNoLetras);
        elNombres.addEventListener("input", limpiarTextoNombre);
    }
    if (elApellidos) {
        elApellidos.addEventListener("keypress", bloquearNoLetras);
        elApellidos.addEventListener("input", limpiarTextoNombre);
    }
    if (elCedula) {
        elCedula.addEventListener("input", function() {
            this.value = this.value.replace(/[^0-9]/g, "").substring(0, 9);
            duplicadosActivos.cedula = false;
        });
    }
    if (elCodigo) {
        elCodigo.addEventListener("input", function() {
            if (this.value.length > 20) this.value = this.value.substring(0, 20);
            duplicadosActivos.codigo = false;
        });
    }
    [
        [elCorreo, 100],
        [elDireccion, 200],
        [elCentroVotacion, 150],
        [elUbicacionFisica, 100],
        [elMotivoEgreso, 300],
    ].forEach(([el, max]) => {
        if (el) {
            el.addEventListener("input", function() {
                if (this.value.length > max) this.value = this.value.substring(0, max);
            });
        }
    });

    const swCarnet = document.getElementById("posee_carnet_switch");
    const divCarnet = document.getElementById("campos_carnet");
    const codCarnet = document.getElementById("id_codigo_carnet");
    const serCarnet = document.getElementById("id_serial_carnet");

    function aplicarVisibilidadCarnet(limpiarSiApagado) {
        if (!swCarnet || !divCarnet) return;
        divCarnet.style.display = swCarnet.checked ? "block" : "none";
        if (!swCarnet.checked && limpiarSiApagado) {
            if (codCarnet) codCarnet.value = "";
            if (serCarnet) serCarnet.value = "";
            ["error_codigo_carnet", "error_serial_carnet"].forEach(id => {
                const err = document.getElementById(id);
                if (err) err.style.display = "none";
            });
        }
    }

    if (swCarnet) {
        if ((codCarnet && codCarnet.value.trim()) || (serCarnet && serCarnet.value.trim())) {
            swCarnet.checked = true;
        }
        aplicarVisibilidadCarnet(false);
        swCarnet.addEventListener("change", function() {
            aplicarVisibilidadCarnet(true);
        });
    }

    function blindarCarnet() {
        this.value = this.value.replace(/[^0-9]/g, "").substring(0, 10);
    }
    if (codCarnet) codCarnet.addEventListener("input", blindarCarnet);
    if (serCarnet) serCarnet.addEventListener("input", blindarCarnet);

    function mostrarErrorDuplicado(inputEl, errElId, data) {
        const errEl = document.getElementById(errElId);
        if (!errEl) return;
        errEl.textContent = "";
        const etiqueta = data.campo === "codigo" ? "Este código ya pertenece a " : "Esta cédula ya pertenece a ";
        errEl.appendChild(document.createTextNode(etiqueta + (data.nombre || "otro trabajador") + ". "));
        if (data.url_editar) {
            const link = document.createElement("a");
            link.href = data.url_editar;
            link.className = "font-weight-bold text-primary ml-1";
            link.textContent = "Ver / Editar ficha";
            errEl.appendChild(link);
        }
        errEl.style.display = "block";
        if (inputEl) {
            inputEl.classList.add("is-invalid");
            inputEl.style.borderColor = "#e74a3b";
        }
    }

    function verificarCampoUnico(campo, valor, inputEl, errElId) {
        const limpio = (valor || "").trim();
        if (!limpio) {
            duplicadosActivos[campo] = false;
            return;
        }
        if (campo === "cedula" && (limpio.length < 6 || limpio.length > 9)) return;
        if (campo === "codigo" && limpio.toUpperCase() === "CONTRATADO") {
            duplicadosActivos.codigo = false;
            return;
        }

        const params = new URLSearchParams();
        params.set(campo, limpio);
        if (trabajadorId) params.set("excluir_id", trabajadorId);

        fetch(urlVerificarCampo + "?" + params.toString(), {
            credentials: "same-origin",
            headers: { "X-Requested-With": "XMLHttpRequest" },
        })
            .then(r => (r.ok ? r.json() : null))
            .then(data => {
                if (!data) return;
                if ((inputEl ? inputEl.value.trim() : "") !== limpio) return;
                if (data.duplicado) {
                    duplicadosActivos[campo] = true;
                    mostrarErrorDuplicado(inputEl, errElId, data);
                } else {
                    duplicadosActivos[campo] = false;
                    const errEl = document.getElementById(errElId);
                    if (errEl && errEl.textContent.includes("ya pertenece")) {
                        errEl.style.display = "none";
                        if (inputEl) {
                            inputEl.classList.remove("is-invalid");
                            inputEl.style.borderColor = "";
                        }
                    }
                }
            })
            .catch(() => {});
    }

    if (elCedula) {
        elCedula.addEventListener("blur", function() {
            verificarCampoUnico("cedula", this.value, elCedula, "error_cedula");
        });
    }
    if (elCodigo) {
        elCodigo.addEventListener("blur", function() {
            verificarCampoUnico("codigo", this.value, elCodigo, "error_codigo");
        });
    }

    try {
        const oldKey = "asic_trabajador_draft_" + window.location.pathname.replace(/[^a-zA-Z0-9_-]/g, "_");
        sessionStorage.removeItem(oldKey);
    } catch (e) {}

    formElement.addEventListener("submit", function(e) {
        if (enviandoFormulario) {
            e.preventDefault();
            return false;
        }

        if (!hayCatalogosConfigurados()) {
            e.preventDefault();
            if (window.jQuery && document.getElementById("modalDatosFaltantes")) {
                window.jQuery("#modalDatosFaltantes").modal("show");
            }
            return false;
        }

        let hasErrors = false;
        let firstErrorEl = null;

        function setFieldError(inputEl, errorElId, msg) {
            if (inputEl) {
                inputEl.classList.add("is-invalid");
                inputEl.style.borderColor = "#e74a3b";
            }
            const errEl = document.getElementById(errorElId);
            if (errEl) {
                errEl.textContent = msg;
                errEl.style.display = "block";
            }
            if (!firstErrorEl && inputEl) firstErrorEl = inputEl;
            hasErrors = true;
        }

        function resetFieldError(inputEl, errorElId) {
            if (inputEl) {
                inputEl.classList.remove("is-invalid");
                inputEl.style.borderColor = "";
            }
            const errEl = document.getElementById(errorElId);
            if (errEl) {
                errEl.textContent = "";
                errEl.style.display = "none";
            }
        }

        if (!elNombres || elNombres.value.trim().length < 2) {
            setFieldError(elNombres, "error_nombres", "Los nombres son obligatorios (mínimo 2 caracteres).");
        } else {
            resetFieldError(elNombres, "error_nombres");
        }

        if (!elApellidos || elApellidos.value.trim().length < 2) {
            setFieldError(elApellidos, "error_apellidos", "Los apellidos son obligatorios (mínimo 2 caracteres).");
        } else {
            resetFieldError(elApellidos, "error_apellidos");
        }

        const cedVal = elCedula ? elCedula.value.trim() : "";
        if (duplicadosActivos.cedula) {
            if (!firstErrorEl && elCedula) firstErrorEl = elCedula;
            hasErrors = true;
        } else if (!cedVal || cedVal.length < 6 || cedVal.length > 9) {
            setFieldError(elCedula, "error_cedula", "La cédula venezolana debe contener entre 6 y 9 dígitos numéricos.");
        } else {
            resetFieldError(elCedula, "error_cedula");
        }

        if (duplicadosActivos.codigo) {
            if (!firstErrorEl && elCodigo) firstErrorEl = elCodigo;
            hasErrors = true;
        }

        if (!elNac || !elNac.value) {
            setFieldError(elNac, "error_fecha_nacimiento", "La fecha de nacimiento es obligatoria.");
        } else if (elEdadShow && elEdadShow.value === "Error") {
            setFieldError(elNac, "error_fecha_nacimiento", "La edad debe estar entre 18 y 120 años.");
        } else {
            resetFieldError(elNac, "error_fecha_nacimiento");
        }

        if (!elIng || !elIng.value) {
            setFieldError(elIng, "error_fecha_ingreso", "La fecha de ingreso es obligatoria.");
        } else if (elAnosShow && elAnosShow.value === "Error") {
            setFieldError(elIng, "error_fecha_ingreso", "La fecha de ingreso no es válida.");
        } else {
            resetFieldError(elIng, "error_fecha_ingreso");
        }

        if (!elGrado || !elGrado.value) {
            setFieldError(elGrado, "error_grado_instruccion", "Debe seleccionar un Grado de Instrucción.");
        } else {
            resetFieldError(elGrado, "error_grado_instruccion");
        }

        if (!elCargo || !elCargo.value) {
            setFieldError(elCargo, "error_cargo", "Debe seleccionar un Cargo.");
        } else {
            resetFieldError(elCargo, "error_cargo");
        }

        if (!elFunc || !elFunc.value) {
            setFieldError(elFunc, "error_funciones", "Debe seleccionar las Funciones correspondientes.");
        } else {
            resetFieldError(elFunc, "error_funciones");
        }

        const estVal = (elEstatus ? elEstatus.value : "").toLowerCase();
        if (ESTATUS_CON_MOTIVO.includes(estVal)) {
            const motVal = elMotivoEgreso ? elMotivoEgreso.value.trim() : "";
            if (!motVal || /^\d+$/.test(motVal)) {
                setFieldError(elMotivoEgreso, "error_motivo_egreso", "Debe indicar un motivo descriptivo para este estatus.");
            } else {
                resetFieldError(elMotivoEgreso, "error_motivo_egreso");
            }
        } else if (elMotivoEgreso) {
            resetFieldError(elMotivoEgreso, "error_motivo_egreso");
        }

        if (selCodTel && selCodTel.value && selCodTel.value !== "none") {
            const numVal = inpNumTel ? inpNumTel.value.trim() : "";
            if (numVal.length !== 7) {
                setFieldError(inpNumTel, "error_telefono", "El número telefónico debe tener 7 dígitos después del prefijo.");
            } else {
                resetFieldError(inpNumTel, "error_telefono");
            }
        } else if (inpNumTel) {
            resetFieldError(inpNumTel, "error_telefono");
        }

        const correoVal = elCorreo ? elCorreo.value.trim() : "";
        if (correoVal && correoVal !== "-" && !/^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$/.test(correoVal)) {
            setFieldError(elCorreo, "error_correo", "Ingrese una dirección de correo válida (ej. usuario@correo.com).");
        } else if (elCorreo) {
            resetFieldError(elCorreo, "error_correo");
        }

        const elDep = document.getElementById("id_dependencia");
        if (!elDep || !elDep.value) {
            setFieldError(elDep, "error_dependencia", "La dependencia es obligatoria.");
        } else {
            resetFieldError(elDep, "error_dependencia");
        }

        if (!elDireccion || elDireccion.value.trim().length < 5) {
            setFieldError(elDireccion, "error_direccion", "La dirección de habitación es obligatoria (mínimo 5 caracteres).");
        } else {
            resetFieldError(elDireccion, "error_direccion");
        }

        if (!elUbicacionFisica || !elUbicacionFisica.value.trim()) {
            setFieldError(elUbicacionFisica, "error_ubicacion_fisica", "La ubicación física es obligatoria.");
        } else {
            resetFieldError(elUbicacionFisica, "error_ubicacion_fisica");
        }

        if (swCarnet && swCarnet.checked) {
            const cVal = codCarnet ? codCarnet.value.trim() : "";
            const sVal = serCarnet ? serCarnet.value.trim() : "";
            if (cVal && cVal.length !== 10) {
                setFieldError(codCarnet, "error_codigo_carnet", "El código de carnet debe tener exactamente 10 dígitos.");
            } else if (codCarnet) {
                resetFieldError(codCarnet, "error_codigo_carnet");
            }
            if (sVal && sVal.length !== 10) {
                setFieldError(serCarnet, "error_serial_carnet", "El serial de carnet debe tener exactamente 10 dígitos.");
            } else if (serCarnet) {
                resetFieldError(serCarnet, "error_serial_carnet");
            }
        }

        if (hasErrors) {
            e.preventDefault();
            if (firstErrorEl) {
                firstErrorEl.scrollIntoView({ behavior: "smooth", block: "center" });
                firstErrorEl.focus();
            }
            return false;
        }

        if (elCargo) elCargo.disabled = false;
        if (elFunc) elFunc.disabled = false;

        enviandoFormulario = true;
        formElement.querySelectorAll('button[type="submit"], input[type="submit"]').forEach(btn => {
            btn.disabled = true;
            if (btn.tagName === "BUTTON") {
                btn.innerHTML = '<i class="fas fa-spinner fa-spin mr-2"></i>Guardando...';
            }
        });
    });

    ["id_nombres", "id_apellidos", "id_cedula", "id_codigo", "id_correo", "id_direccion", "id_centro_votacion", "id_ubicacion_fisica", "id_motivo_egreso", "id_codigo_carnet", "id_serial_carnet"].forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener("input", function() {
                this.classList.remove("is-invalid");
                this.style.borderColor = "";
                const err = document.getElementById("error_" + id.replace("id_", ""));
                if (err) err.style.display = "none";
            });
        }
    });
    ["id_grado_instruccion", "id_cargo", "id_funciones", "id_dependencia"].forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener("change", function() {
                this.classList.remove("is-invalid");
                this.style.borderColor = "";
                const err = document.getElementById("error_" + id.replace("id_", ""));
                if (err) err.style.display = "none";
            });
        }
    });
});

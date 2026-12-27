let modoManualActivo = false;

let modelosHabilitados = false;

function setModelosHabilitado(habilitar) {
    modelosHabilitados = habilitar;
    const sel = document.getElementById("iaModelSelect");
    const input = document.getElementById("iaModelInput");
    const helper = document.getElementById("iaModelHelper");
    if (sel) {
        sel.disabled = !habilitar;
    }
    if (input) {
        input.disabled = !habilitar;
    }
    if (helper) {
        if (habilitar) {
            helper.textContent = "Selecciona un modelo detectado en el desplegable o pulsa 'Introducir manual'.";
            helper.className = "helper-text text-success";
        } else {
            helper.textContent = "Escribe la clave y pulsa 'Verificar y Detectar Modelos' para ver los modelos.";
            helper.className = "helper-text text-warning";
        }
    }
}

function toggleModoManual() {
    modoManualActivo = !modoManualActivo;
    const wrapperInput = document.getElementById("wrapperModelInput");
    const wrapperSelect = document.getElementById("wrapperModelSelect");
    const btnManual = document.getElementById("btnModoManual");
    if (modoManualActivo) {
        if (wrapperInput) wrapperInput.classList.remove("d-none");
        if (wrapperSelect) wrapperSelect.classList.add("d-none");
        if (btnManual) {
            btnManual.innerHTML = '<i class="fas fa-list mr-1"></i> Modo lista';
            btnManual.className = "btn btn-sm btn-info py-0 px-2";
        }
        document.getElementById("iaModelInput")?.focus();
    } else {
        if (wrapperInput) wrapperInput.classList.add("d-none");
        if (wrapperSelect) wrapperSelect.classList.remove("d-none");
        if (btnManual) {
            btnManual.innerHTML = '<i class="fas fa-edit mr-1"></i> Introducir manual';
            btnManual.className = "btn btn-sm btn-outline-secondary py-0 px-2";
        }
    }
}

function onModelSelectChange(sel) {
    const modelInput = document.getElementById("iaModelInput");
    if (!sel || !modelInput) return;
    if (sel.value === "__custom__") {
        modoManualActivo = false;
        toggleModoManual();
    } else if (sel.value) {
        modelInput.value = sel.value;
    }
}

function actualizarSelectModelos(modelos, modeloActual, errorMsg) {
    const sel = document.getElementById("iaModelSelect");
    const statusDiv = document.getElementById("statusModelos");
    const modelInput = document.getElementById("iaModelInput");
    const apiFeedback = document.getElementById("apiKeyFeedback");
    if (!sel) return;
    sel.innerHTML = "";
    if (modelos && modelos.length > 0) {
        setModelosHabilitado(true);
        const defOpt = document.createElement("option");
        defOpt.value = "";
        defOpt.textContent = `-- Selecciona un modelo (${modelos.length} disponibles) --`;
        sel.appendChild(defOpt);
        let seleccionado = false;
        modelos.forEach(m => {
            const opt = document.createElement("option");
            opt.value = m;
            opt.textContent = m;
            if (modeloActual && m === modeloActual) {
                opt.selected = true;
                seleccionado = true;
            }
            sel.appendChild(opt);
        });
        if (modeloActual && !seleccionado) {
            const optActual = document.createElement("option");
            optActual.value = modeloActual;
            optActual.textContent = `${modeloActual} (Configurado actualmente)`;
            optActual.selected = true;
            sel.insertBefore(optActual, sel.children[1] || null);
            seleccionado = true;
        }
        if (!seleccionado && modelos.length > 0) {
            sel.children[1].selected = true;
            if (modelInput) modelInput.value = modelos[0];
        }
        const customOpt = document.createElement("option");
        customOpt.value = "__custom__";
        customOpt.textContent = "Escribir otro modelo manualmente...";
        sel.appendChild(customOpt);
        if (statusDiv) {
            statusDiv.classList.remove("d-none");
            statusDiv.className = "small text-success my-1 font-weight-bold";
            statusDiv.innerHTML = `<i class="fas fa-check-circle mr-1"></i> ${modelos.length} modelos disponibles desde la API.`;
        }
        if (apiFeedback) {
            apiFeedback.className = "small text-success font-weight-bold";
            apiFeedback.innerHTML = `<i class="fas fa-check-circle mr-1"></i> Clave válida y conexión verificada.`;
        }
    } else {
        setModelosHabilitado(false);
        const opt = document.createElement("option");
        opt.value = "";
        opt.textContent = "No se obtuvieron modelos. Pulsa 'Introducir manual' o revisa la clave.";
        sel.appendChild(opt);
        if (statusDiv) {
            statusDiv.classList.remove("d-none");
            statusDiv.className = "small text-danger my-1";
            statusDiv.innerHTML = `<i class="fas fa-times-circle mr-1"></i> ${errorMsg || "No se obtuvieron modelos del proveedor."}`;
        }
        if (apiFeedback) {
            apiFeedback.className = "small text-danger";
            apiFeedback.innerHTML = `<i class="fas fa-times-circle mr-1"></i> ${errorMsg || "No se pudo validar la clave con el proveedor."}`;
        }
    }
}

async function verificarYDetectarModelos() {
    const endpointEl = document.getElementById("endpointInput");
    const apiKeyEl = document.getElementById("apiKeyInput");
    const modelInput = document.getElementById("iaModelInput");
    const spinner = document.getElementById("spinnerModelos");
    const statusDiv = document.getElementById("statusModelos");
    const apiFeedback = document.getElementById("apiKeyFeedback");
    const btnVerificar = document.getElementById("btnVerificarApiKey");
    const csrfToken = document.querySelector('input[name="csrfmiddlewaretoken"]')?.value || "";
    const endpoint = endpointEl?.value || "";
    const apiKey = apiKeyEl?.value || "";
    const modeloActual = modelInput?.value || "";
    if (!endpoint) {
        alert("Por favor selecciona un proveedor o ingresa la URL del endpoint primero.");
        return;
    }
    const esOllama = endpoint.includes("11434");
    if (!apiKey && !esOllama) {
        if (apiFeedback) {
            apiFeedback.className = "small text-warning mt-1";
            apiFeedback.innerHTML = `<i class="fas fa-exclamation-circle mr-1"></i> Escribe la clave y luego pulsa 'Verificar y Detectar Modelos'.`;
        }
        apiKeyEl?.focus();
        return;
    }
    if (spinner) spinner.classList.remove("d-none");
    if (statusDiv) statusDiv.classList.add("d-none");
    if (btnVerificar) {
        btnVerificar.disabled = true;
        btnVerificar.innerHTML = '<i class="fas fa-spinner fa-spin mr-1"></i> Verificando...';
    }
    try {
        const formData = new FormData;
        formData.append("endpoint", endpoint);
        formData.append("api_key", apiKey);
        formData.append("csrfmiddlewaretoken", csrfToken);
        const resp = await fetch(ASIC_DATOS.url_detectar_modelos_ia, {
            method: "POST",
            body: formData,
            headers: {
                "X-CSRFToken": csrfToken
            }
        });
        const data = await resp.json();
        const modelos = data.modelos || [];
        if (data.ok && modelos.length > 0) {
            actualizarSelectModelos(modelos, modeloActual, "");
        } else {
            actualizarSelectModelos([], modeloActual, data.error || "No se detectaron modelos.");
        }
    } catch (e) {
        console.error("Error al verificar y consultar modelos:", e);
        actualizarSelectModelos([], modeloActual, "Error de conexión con el servicio local.");
    } finally {
        if (spinner) spinner.classList.add("d-none");
        if (btnVerificar) {
            btnVerificar.disabled = false;
            btnVerificar.innerHTML = '<i class="fas fa-check-circle mr-1"></i> Verificar y Detectar Modelos';
        }
    }
}

function aplicarPresetIA(proveedor) {
    const endpointEl = document.getElementById("endpointInput");
    const modelEl = document.getElementById("iaModelInput");
    const sel = document.getElementById("iaModelSelect");
    const apiFeedback = document.getElementById("apiKeyFeedback");
    const statusDiv = document.getElementById("statusModelos");
    const apiKeyEl = document.getElementById("apiKeyInput");
    if (!endpointEl || !modelEl) return;
    if (apiFeedback) apiFeedback.innerHTML = "";
    if (statusDiv) {
        statusDiv.innerHTML = "";
        statusDiv.classList.add("d-none");
    }
    if (proveedor === "groq") {
        endpointEl.value = "https://api.groq.com/openai/v1/chat/completions";
    } else if (proveedor === "openai") {
        endpointEl.value = "https://api.openai.com/v1/chat/completions";
    } else if (proveedor === "claude") {
        endpointEl.value = "https://api.anthropic.com/v1/messages";
    } else if (proveedor === "deepseek") {
        endpointEl.value = "https://api.deepseek.com/chat/completions";
    } else if (proveedor === "ollama") {
        endpointEl.value = "http://localhost:11434/v1/chat/completions";
    } else if (proveedor === "openrouter") {
        endpointEl.value = "https://openrouter.ai/api/v1/chat/completions";
    } else if (proveedor === "gemini") {
        endpointEl.value = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent";
    }
    if (proveedor === "ollama") {
        verificarYDetectarModelos();
    } else {
        setModelosHabilitado(false);
        if (sel) {
            sel.innerHTML = '<option value="">Escribe la clave y pulsa "Verificar" para ver los modelos</option>';
        }
        if (apiFeedback) {
            apiFeedback.className = "small text-muted mt-1";
            apiFeedback.innerHTML = '<i class="fas fa-info-circle mr-1"></i> Proveedor seleccionado. Escribe la clave y pulsa <b>"Verificar y Detectar Modelos"</b>.';
        }
    }
}

document.addEventListener("DOMContentLoaded", function() {
    const modelInput = document.getElementById("iaModelInput");
    document.getElementById("formIA")?.addEventListener("submit", function() {
        const input = document.getElementById("iaModelInput");
        if (input) input.disabled = false;
    });
    if (modelInput && modelInput.value) {
        setModelosHabilitado(true);
        const sel = document.getElementById("iaModelSelect");
        if (sel) {
            sel.innerHTML = `<option value="${modelInput.value}" selected>${modelInput.value} (Configurado actualmente)</option>`;
        }
    } else {
        setModelosHabilitado(false);
    }
});

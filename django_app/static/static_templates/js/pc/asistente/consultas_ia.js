    function cargarLibreriasDeLaRespuesta(contenedor) {
        if (contenedor.querySelector('.mermaid')) {
            cargarLibreria(window.ASIC_LIBRERIAS.mermaid).then(() => {
                const esOscuro = document.documentElement.getAttribute('data-theme') === 'dark' || document.body.classList.contains('dark-mode');
                mermaid.initialize({
                    startOnLoad: false,
                    securityLevel: 'strict',
                    theme: esOscuro ? 'dark' : 'default'
                });
            }).catch((e) => console.warn("Error configurando Mermaid:", e));
        }
        if (contenedor.querySelector('canvas')) {
            cargarLibreria(window.ASIC_LIBRERIAS.chart).catch((e) => console.warn("Error cargando gráficas:", e));
        }
    }

    const ui = {
      form: document.getElementById('consulta-form'),
      input: document.getElementById('pregunta'),
      btnEnviar: document.getElementById('btn-enviar'),
      responseArea: document.getElementById('response-area'),
      scrollContent: document.getElementById('contenido-scroll'),
      chatHilo: document.getElementById('chat-hilo-pc'),
      textoRespuesta: document.getElementById('texto-respuesta'),
      placeholder: document.getElementById('placeholder-text'),
      spinner: document.getElementById('spinnerCarga'),
      readingInd: document.getElementById('reading-indicator'),
      btnLeer: document.getElementById('btn-leer'),
      btnExportarCsv: document.getElementById('btn-exportar-csv'),
      charCounter: document.getElementById('char-counter'),
      charWarning: document.getElementById('char-warning')
    };

    function actualizarBotonCsv() {
        if (!ui.btnExportarCsv || !ui.textoRespuesta) return;
        const tieneTabla = Boolean(ui.textoRespuesta.querySelector('table'));
        ui.btnExportarCsv.style.display = tieneTabla ? 'inline-flex' : 'none';
    }

    window.copiarUltimaRespuesta = function() {
        if (!ui.textoRespuesta) return;
        const texto = limpiarTextoParaVoz(ui.textoRespuesta.innerHTML);
        if (!texto) return;
        const avisar = () => {
            if (typeof window.showToast === 'function') {
                window.showToast('success', 'Copiado', 'Respuesta copiada al portapapeles.', 2200);
            }
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(texto).then(avisar).catch(() => {});
        }
    };

    window.exportarTablaRespuestaCSV = function() {
        if (!ui.textoRespuesta) return;
        const tabla = ui.textoRespuesta.querySelector('table');
        if (!tabla) return;
        const filas = Array.from(tabla.querySelectorAll('tr')).map(tr =>
            Array.from(tr.querySelectorAll('th, td')).map(celda => {
                const limpio = (celda.innerText || '').replace(/\s+/g, ' ').trim().replace(/"/g, '""');
                return `"${limpio}"`;
            }).join(',')
        );
        const blob = new Blob(['\uFEFF' + filas.join('\r\n')], { type: 'text/csv;charset=utf-8;' });
        const enlace = document.createElement('a');
        enlace.href = URL.createObjectURL(blob);
        enlace.download = `asistente_asic_${new Date().toISOString().slice(0, 10)}.csv`;
        document.body.appendChild(enlace);
        enlace.click();
        enlace.remove();
        URL.revokeObjectURL(enlace.href);
    };

    document.querySelectorAll('.ia-chip-pc').forEach(chip => {
        chip.addEventListener('click', () => {
            const prompt = chip.getAttribute('data-prompt') || '';
            if (!prompt || !ui.input || !ui.form) return;
            ui.input.value = prompt;
            actualizarContador();
            ui.form.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
        });
    });

    if (ui.input && ui.form) {
        ui.input.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                ui.form.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
            }
        });
    }

    if (ui.textoRespuesta) {
        cargarLibreriasDeLaRespuesta(ui.textoRespuesta);
        actualizarBotonCsv();
    }

    let synth = window.speechSynthesis;
    let recognition = null;
    let reconociendo = false;
    let consultaFuePorVoz = false;

    function stopCargaAudio() {
        if (window.ASIC_Audio && window.ASIC_Audio.library && window.ASIC_Audio.library.aiLoading) {
            window.ASIC_Audio.library.aiLoading.pause();
            window.ASIC_Audio.library.aiLoading.currentTime = 0;
        }
    }

    function actualizarContador() {
        if (!ui.input) return;
        const len = ui.input.value.length;
        if (ui.charCounter) ui.charCounter.innerText = `${len} / 1000 caracteres`;
        if (ui.charWarning) ui.charWarning.style.display = (len >= 950) ? 'inline' : 'none';
    }

    if (ui.input) {
        ui.input.addEventListener('input', () => {
            actualizarContador();

            consultaFuePorVoz = false;
            sessionStorage.removeItem('voiceSearch');
        });
        actualizarContador();
    }

    function ejecutarScriptsEnContenedor(contenedor) {
        if (!contenedor) return;
        cargarLibreriasDeLaRespuesta(contenedor);
        const scripts = contenedor.querySelectorAll('script');
        scripts.forEach(oldScript => {
            const newScript = document.createElement('script');
            Array.from(oldScript.attributes).forEach(attr => newScript.setAttribute(attr.name, attr.value));
            newScript.appendChild(document.createTextNode(oldScript.innerHTML));
            oldScript.parentNode.replaceChild(newScript, oldScript);
        });
    }

    function limpiarTextoParaVoz(textoHtml) {
        if (!textoHtml) return "";
        const temp = document.createElement('div');
        temp.innerHTML = textoHtml;

        temp.querySelectorAll('script, style, .mermaid, .mermaid-container, canvas, .ia-diagram-card, .chartjs-size-monitor').forEach(el => el.remove());

        temp.querySelectorAll('table').forEach(tabla => {
            const filas = tabla.querySelectorAll('tbody tr').length;
            const resumen = document.createTextNode(filas > 0 ? ` Se generó una tabla detallada con ${filas} registros en pantalla. ` : ' ');
            tabla.parentNode.replaceChild(resumen, tabla);
        });

        let texto = temp.textContent || temp.innerText || "";
        texto = texto.replace(/[•●▪■📌👥📊📈🏥📋🎂🎯💡]/g, ' ');
        texto = texto.replace(/C\.I:?/gi, 'Cédula ');
        texto = texto.replace(/\bV-\b/gi, 'V ');
        texto = texto.replace(/E-\b/gi, 'E ');
        texto = texto.replace(/MERMAID SVG/gi, '');
        texto = texto.replace(/\s+/g, ' ').trim();
        return texto;
    }

    function reproducirStreamingVisual(container, htmlContent, callback) {
        const tempDiv = document.createElement('div');
        tempDiv.innerHTML = htmlContent;
        const children = Array.from(tempDiv.children);

        if (children.length > 0) {
            container.innerHTML = '';
            let idx = 0;
            function renderNextBlock() {
                if (idx < children.length) {
                    const child = children[idx];
                    child.style.opacity = '0';
                    child.style.transform = 'translateY(10px)';
                    child.style.transition = 'opacity 0.22s ease-out, transform 0.22s ease-out';
                    container.appendChild(child);
                    requestAnimationFrame(() => {
                        child.style.opacity = '1';
                        child.style.transform = 'translateY(0)';
                    });
                    ui.scrollContent.scrollTop = ui.scrollContent.scrollHeight;
                    idx++;
                    setTimeout(renderNextBlock, 60);
                } else {
                    ejecutarScriptsEnContenedor(container);
                    if (callback) callback();
                }
            }
            renderNextBlock();
        } else {
            container.innerHTML = htmlContent;
            ejecutarScriptsEnContenedor(container);
            if (callback) callback();
        }
    }

    function actualizarBadgeMemoria(count) {
        const badge = document.getElementById('badge-memoria');
        const countEl = document.getElementById('count-memoria');
        if (badge && countEl) {
            countEl.innerText = count || 0;
            badge.style.display = (count > 0) ? 'inline-block' : 'none';
        }
    }

    async function limpiarMemoriaConversacion() {
        const ok = await window.asicConfirm("¿Deseas reiniciar la memoria del asistente para comenzar una nueva consulta sin contexto previo?", {
            titulo: 'Reiniciar Memoria IA',
            textoConfirmar: 'Sí, reiniciar',
            peligro: false,
            icono: 'fas fa-broom'
        });
        if (!ok) return;
        try {
            const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
            const fd = new FormData();
            fd.append('accion', 'limpiar_historial');
            fd.append('csrfmiddlewaretoken', csrfToken);
            const res = await fetch(window.location.href, {
                method: 'POST',
                headers: { 'X-Requested-With': 'XMLHttpRequest' },
                body: fd
            });
            const data = await res.json();
            if (data.status === 'ok') {
                actualizarBadgeMemoria(0);
                if (ui.chatHilo) ui.chatHilo.innerHTML = '';
                if (ui.textoRespuesta) {
                    ui.textoRespuesta.innerHTML = '';
                    ui.textoRespuesta.style.display = 'none';
                }
                if (ui.placeholder) ui.placeholder.style.display = 'block';
                const btnContainer = document.getElementById('btn-leer-container');
                if (btnContainer) btnContainer.style.display = 'none';
                if (window.ASIC_Audio) window.ASIC_Audio.play('click');
            }
        } catch(err) {
            console.warn("Error al limpiar memoria:", err);
        }
    }

    if(ui.form) {
      ui.form.onsubmit = async (e) => {
        e.preventDefault();
        const val = (ui.input.value || "").trim();
        if(!val) return;

        if(synth && synth.speaking) {
            synth.cancel();
            resetLecturaUI();
        }

        if(window.ASIC_Audio) {
            window.ASIC_Audio.play('aiSearch');
            window.ASIC_Audio.play('aiLoading');
            if (window.ASIC_Audio.library && window.ASIC_Audio.library.aiLoading) {
                window.ASIC_Audio.library.aiLoading.loop = true;
            }
        }

        if(ui.placeholder) ui.placeholder.style.display = 'none';
        if (ui.chatHilo && ui.textoRespuesta && ui.textoRespuesta.innerHTML.trim()) {

            const burbujaPrev = document.createElement('div');
            burbujaPrev.className = 'ia-pc-msg-bot';
            burbujaPrev.innerHTML = '<div class="ia-pc-msg-bot-meta"><span><i class="fas fa-robot me-1"></i> Asistente ASIC</span></div>' + ui.textoRespuesta.innerHTML;
            ui.chatHilo.appendChild(burbujaPrev);
            ui.textoRespuesta.innerHTML = '';
        }
        if (ui.chatHilo) {
            const burbujaUsr = document.createElement('div');
            burbujaUsr.className = 'ia-pc-msg-user';
            burbujaUsr.textContent = val;
            ui.chatHilo.appendChild(burbujaUsr);
            ui.scrollContent.scrollTop = ui.scrollContent.scrollHeight;
        }
        if(ui.spinner) ui.spinner.style.display = 'block';
        if(ui.responseArea) ui.responseArea.classList.add('active');
        if(ui.textoRespuesta) {
            ui.textoRespuesta.style.opacity = '0.2';
        }
        if(ui.btnEnviar) ui.btnEnviar.disabled = true;

        const formData = new FormData(ui.form);
        formData.append('modo_async', '1');
        ui.input.value = '';
        actualizarContador();

        try {
            const csrfToken = formData.get('csrfmiddlewaretoken') || '';
            const res = await fetch(window.location.href, {
                method: 'POST',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'X-CSRFToken': csrfToken
                },
                body: formData
            });

            stopCargaAudio();
            if(ui.spinner) ui.spinner.style.display = 'none';
            if(ui.btnEnviar) ui.btnEnviar.disabled = false;

            if (!res.ok) {
                throw new Error(`Error en el servidor de IA (Código ${res.status})`);
            }

            const data = await res.json();
            const htmlRes = data.respuesta || "Sin respuesta del asistente.";
            if (typeof data.historial_count !== 'undefined') {
                actualizarBadgeMemoria(data.historial_count);
            }

            if(ui.textoRespuesta) {
                ui.textoRespuesta.style.display = 'block';
                ui.textoRespuesta.style.opacity = '1';

                reproducirStreamingVisual(ui.textoRespuesta, htmlRes, () => {
                    if(window.ASIC_Audio) window.ASIC_Audio.play('aiResponse');
                    const btnContainer = document.getElementById('btn-leer-container');
                    if(btnContainer) btnContainer.style.display = 'flex';
                    actualizarBotonCsv();

                    const responderConVoz = consultaFuePorVoz || (sessionStorage.getItem('voiceSearch') === 'true');
                    if (responderConVoz) {
                        setTimeout(() => {
                            const textoParaHablar = limpiarTextoParaVoz(ui.textoRespuesta.innerHTML);
                            reproducirTexto(textoParaHablar);
                            consultaFuePorVoz = false;
                            sessionStorage.removeItem('voiceSearch');
                        }, 400);
                    } else {
                        resetLecturaUI();
                    }
                });
            }

        } catch(err) {
            stopCargaAudio();
            if(ui.spinner) ui.spinner.style.display = 'none';
            if(ui.btnEnviar) ui.btnEnviar.disabled = false;
            if(ui.textoRespuesta) {
                ui.textoRespuesta.style.display = 'block';
                ui.textoRespuesta.style.opacity = '1';
                ui.textoRespuesta.innerHTML = `<div style="color:#ff4d4d; padding:15px; border-left:4px solid #ff4d4d; background:rgba(255,77,77,0.08); border-radius:0 8px 8px 0;"><i class="fas fa-exclamation-triangle"></i> ${err.message}</div>`;
            }
        }
      };
    }

    window.ejecutarConfirmacionIA = async function(btn) {
        if (!btn || btn.disabled) return;
        const token = btn.getAttribute('data-token') || '';
        const parent = btn.parentElement;
        if (parent) {
            parent.querySelectorAll('button').forEach(b => b.disabled = true);
        }
        btn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i> Guardando en BD...';

        if (window.ASIC_Audio) {
            window.ASIC_Audio.play('click');
            window.ASIC_Audio.play('aiLoading');
            if (window.ASIC_Audio.library && window.ASIC_Audio.library.aiLoading) {
                window.ASIC_Audio.library.aiLoading.loop = true;
            }
        }

        try {
            const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
            const fd = new FormData();
            fd.append('accion', 'confirmar_accion_ia');
            fd.append('token', token);
            fd.append('csrfmiddlewaretoken', csrfToken);
            fd.append('modo_async', '1');

            const res = await fetch(window.location.href, {
                method: 'POST',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'X-CSRFToken': csrfToken
                },
                body: fd
            });

            stopCargaAudio();

            if (!res.ok) {
                const errData = await res.json().catch(() => ({}));
                throw new Error(errData.mensaje || `Error en el servidor (Código ${res.status})`);
            }

            const data = await res.json();
            const htmlRes = data.resultado_html || data.respuesta || "Operación procesada con éxito.";

            if (typeof data.historial_count !== 'undefined') {
                actualizarBadgeMemoria(data.historial_count);
            }

            if (ui.textoRespuesta) {
                ui.textoRespuesta.style.display = 'block';
                ui.textoRespuesta.style.opacity = '1';
                reproducirStreamingVisual(ui.textoRespuesta, htmlRes, () => {
                    if (window.ASIC_Audio) window.ASIC_Audio.play('aiResponse');
                    const btnContainer = document.getElementById('btn-leer-container');
                    if (btnContainer) btnContainer.style.display = 'flex';
                    resetLecturaUI();
                });
            }
        } catch (err) {
            stopCargaAudio();
            if (btn) {
                btn.innerHTML = '<i class="fas fa-exclamation-circle me-2"></i> Error';
            }
            alert(err.message);
        }
    };

    window.ejecutarCancelacionIA = async function(btn) {
        if (!btn || btn.disabled) return;
        const token = btn.getAttribute('data-token') || '';
        const parent = btn.parentElement;
        if (parent) {
            parent.querySelectorAll('button').forEach(b => b.disabled = true);
        }
        btn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i> Cancelando...';

        if (window.ASIC_Audio) window.ASIC_Audio.play('click');

        try {
            const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
            const fd = new FormData();
            fd.append('accion', 'cancelar_accion_ia');
            fd.append('token', token);
            fd.append('csrfmiddlewaretoken', csrfToken);
            fd.append('modo_async', '1');

            const res = await fetch(window.location.href, {
                method: 'POST',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'X-CSRFToken': csrfToken
                },
                body: fd
            });

            if (!res.ok) {
                throw new Error(`Error en el servidor (Código ${res.status})`);
            }

            const data = await res.json();
            const htmlRes = data.resultado_html || data.respuesta || "Operación cancelada.";

            if (typeof data.historial_count !== 'undefined') {
                actualizarBadgeMemoria(data.historial_count);
            }

            if (ui.textoRespuesta) {
                ui.textoRespuesta.style.display = 'block';
                ui.textoRespuesta.style.opacity = '1';
                reproducirStreamingVisual(ui.textoRespuesta, htmlRes, () => {
                    if (window.ASIC_Audio) window.ASIC_Audio.play('aiResponse');
                    resetLecturaUI();
                });
            }
        } catch (err) {
            alert(err.message);
        }
    };

    document.addEventListener('click', function(e) {
        const btnConf = e.target.closest('.btn-confirmar-ia');
        if (btnConf) {
            e.preventDefault();
            window.ejecutarConfirmacionIA(btnConf);
            return;
        }
        const btnCanc = e.target.closest('.btn-cancelar-ia');
        if (btnCanc) {
            e.preventDefault();
            window.ejecutarCancelacionIA(btnCanc);
            return;
        }
    });

    let keepAliveTTSInterval = null;

    if (synth && synth.onvoiceschanged !== undefined) {
        synth.onvoiceschanged = () => {
            if (synth.getVoices) synth.getVoices();
        };
    }

    const MENSAJES_DICTADO = {
        'not-allowed': 'Permite el uso del micrófono en tu navegador para dictar.',
        'service-not-allowed': 'Este navegador tiene bloqueado el dictado por voz. Prueba con Chrome o Edge.',
        'network': 'Este navegador no pudo conectar con su servicio de dictado. Revisa tu internet o prueba con Chrome o Edge.',
        'audio-capture': 'No se encontró un micrófono en este equipo.',
    };

    function prepararBotonDictado() {
        const btn = document.getElementById("btn-microfono");
        if (btn && !(window.SpeechRecognition || window.webkitSpeechRecognition)) {
            btn.style.display = 'none';
        }
    }

    function iniciarReconocimientoVoz() {
        if (reconociendo) {
            if (recognition) recognition.stop();
            return;
        }
        const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRec) {
            prepararBotonDictado();
            return;
        }
        const btn = document.getElementById("btn-microfono");
        recognition = new SpeechRec();
        recognition.lang = "es-VE";
        recognition.interimResults = false;
        recognition.onresult = (e) => {
            const transcript = e.results[0][0].transcript;
            if (!transcript || !transcript.trim()) return;
            if (ui.input) {
                ui.input.value = transcript.trim();
                actualizarContador();
            }
            consultaFuePorVoz = true;
            sessionStorage.setItem('voiceSearch', 'true');
            setTimeout(() => {
                if (ui.form) ui.form.dispatchEvent(new Event('submit'));
            }, 250);
        };
        recognition.onerror = (e) => {
            if (e.error !== 'no-speech' && e.error !== 'aborted') {
                alert(MENSAJES_DICTADO[e.error] || 'No se pudo usar el dictado por voz en este navegador.');
            }
        };
        recognition.onend = () => resetMicUI();
        try {
            recognition.start();
        } catch (e) {
            resetMicUI();
            return;
        }
        reconociendo = true;
        if (window.ASIC_Audio) window.ASIC_Audio.play('click');
        if (btn) {
            btn.innerHTML = '<i class="fas fa-stop-circle text-danger fa-beat me-1"></i> <span style="color:#ff4d4d; font-weight:bold;">Escuchando... (Toca para detener)</span>';
            btn.style.borderColor = '#ff4d4d';
            btn.style.background = 'rgba(255, 77, 77, 0.12)';
        }
    }

    function resetMicUI() {
        reconociendo = false;
        const btn = document.getElementById("btn-microfono");
        if (btn) {
            btn.innerHTML = '<i class="fas fa-microphone me-1"></i> Dictar por Voz';
            btn.style.borderColor = 'rgba(255,255,255,0.15)';
            btn.style.background = 'transparent';
        }
    }

    function toggleLecturaManual() {
        if (synth && (synth.speaking || synth.pending)) {
            synth.cancel();
            if (keepAliveTTSInterval) clearInterval(keepAliveTTSInterval);
            resetLecturaUI();
            return;
        }
        if (ui.textoRespuesta) {
            reproducirTexto(limpiarTextoParaVoz(ui.textoRespuesta.innerHTML), true);
        }
    }

    function reproducirTexto(textoLimpio, avisarSiNoHayVoz = false) {
        if (!textoLimpio || !textoLimpio.trim() || !synth) return;
        if (synth.speaking || synth.pending) {
            synth.cancel();
            if (keepAliveTTSInterval) clearInterval(keepAliveTTSInterval);
        }

        const voces = synth.getVoices ? synth.getVoices() : [];
        const utterance = new SpeechSynthesisUtterance(textoLimpio);
        utterance.lang = 'es-ES';
        const vozOptima = voces.find(v => v.lang && v.lang.toLowerCase().startsWith('es'));
        if (vozOptima) utterance.voice = vozOptima;
        utterance.onend = () => resetLecturaUI();
        utterance.onerror = (e) => {
            resetLecturaUI();
            if (avisarSiNoHayVoz && e.error !== 'canceled' && e.error !== 'interrupted') {
                alert('Este navegador no tiene voces instaladas para leer en voz alta.');
            }
        };

        if (ui.readingInd) ui.readingInd.style.opacity = '1';
        const btnLeer = document.getElementById('btn-leer');
        if (btnLeer) {
            btnLeer.style.borderColor = '#ff4d4d';
            btnLeer.style.color = '#ff4d4d';
            btnLeer.innerHTML = '<i class="fas fa-stop text-danger me-1"></i> <span id="txt-btn-leer">Detener voz</span>';
        }
        synth.speak(utterance);
    }

    function resetLecturaUI() {
        if (keepAliveTTSInterval) clearInterval(keepAliveTTSInterval);
        if (ui.readingInd) ui.readingInd.style.opacity = '0';
        const btnLeer = document.getElementById('btn-leer');
        if (btnLeer) {
            btnLeer.style.borderColor = 'var(--neon-cyan)';
            btnLeer.style.color = 'var(--neon-cyan)';
            btnLeer.innerHTML = '<i class="fas fa-volume-up me-1"></i> <span id="txt-btn-leer">Escuchar respuesta</span>';
        }
    }

    document.addEventListener("DOMContentLoaded", () => {
        prepararBotonDictado();
        if (synth) synth.cancel();
        if (ui.textoRespuesta && ui.textoRespuesta.innerText.trim()) {
            ejecutarScriptsEnContenedor(ui.textoRespuesta);
            if (window.ASIC_Audio) window.ASIC_Audio.play('aiResponse');
            const responderConVoz = sessionStorage.getItem('voiceSearch') === 'true';
            if (responderConVoz) {
                setTimeout(() => {
                    const textoParaHablar = limpiarTextoParaVoz(ui.textoRespuesta.innerHTML);
                    reproducirTexto(textoParaHablar);
                    sessionStorage.removeItem('voiceSearch');
                }, 600);
            }
        }
    });

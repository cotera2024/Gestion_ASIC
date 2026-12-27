function cargarLibreriasDeLaRespuesta(contenedor) {
    if (!contenedor) return;
    if (contenedor.querySelector('.mermaid')) {
        cargarLibreria(window.ASIC_LIBRERIAS.mermaid).then(() => {
            const esOscuro = document.documentElement.getAttribute('data-theme') === 'dark' || document.body.classList.contains('dark-mode');
            mermaid.initialize({
                startOnLoad: false,
                theme: esOscuro ? 'dark' : 'default',
                securityLevel: 'strict'
            });
        }).catch((e) => console.warn("Error configurando Mermaid:", e));
    }
    if (contenedor.querySelector('canvas')) {
        cargarLibreria(window.ASIC_LIBRERIAS.chart).catch((e) => console.warn("Error cargando gráficas:", e));
    }
}

document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('consulta-form');
    const inputPregunta = document.getElementById('pregunta');
    const btnEnviar = document.getElementById('btn-enviar-mobile');
    const scrollContainer = document.getElementById('main-scroll');
    const emptyState = document.getElementById('ia-empty-state');
    const chatThread = document.getElementById('ia-chat-thread');
    const btnAudioToggle = document.getElementById('btn-audio-toggle');
    const btnMicrofono = document.getElementById('btn-microfono');
    const btnLimpiarMemoria = document.getElementById('btn-limpiar-memoria');
    const badgeMemoria = document.getElementById('badge-memoria-mobile');
    const countMemoria = document.getElementById('count-memoria');
    const readingIndicator = document.getElementById('reading-indicator-mobile');
    const btnDetenerVoz = document.getElementById('btn-detener-voz-mobile');
    const charCounter = document.getElementById('char-counter-mobile');
    const micStatusHint = document.getElementById('mic-status-hint');
    let textoRespuesta = document.getElementById('texto-respuesta');

    let audioHabilitado = true;
    let reconociendo = false;
    let recognition = null;
    let consultaFuePorVoz = false;
    const synth = ('speechSynthesis' in window) ? window.speechSynthesis : null;
    let keepAliveTTSInterval = null;
    let ttsCola = [];
    let ttsUtteranceActual = null;
    let ttsSesionId = 0;

    if (synth) {
        if (synth.getVoices) synth.getVoices();
        if (synth.onvoiceschanged !== undefined) {
            synth.onvoiceschanged = () => {
                if (synth.getVoices) synth.getVoices();
            };
        }
    }

    function desbloquearSintesisVoz() {
        if (!synth) return;
        try {
            if (synth.paused && synth.resume) synth.resume();
            const silencio = new SpeechSynthesisUtterance('');
            silencio.volume = 0;
            silencio.rate = 10;
            synth.speak(silencio);
        } catch (e) {

        }
    }

    function scrollAlFondo() {
        if (scrollContainer) {
            requestAnimationFrame(() => {
                scrollContainer.scrollTop = scrollContainer.scrollHeight;
            });
        }
    }

    function stopCargaAudio() {
        if (window.ASIC_Audio && window.ASIC_Audio.library && window.ASIC_Audio.library.aiLoading) {
            window.ASIC_Audio.library.aiLoading.pause();
            window.ASIC_Audio.library.aiLoading.currentTime = 0;
        }
    }

    function actualizarBadgeMemoria(count) {
        if (badgeMemoria && countMemoria) {
            const num = parseInt(count || 0, 10);
            countMemoria.textContent = num;
            badgeMemoria.style.display = num > 0 ? 'inline-flex' : 'none';
        }
    }

    function actualizarAlturaYContador() {
        if (!inputPregunta) return;
        inputPregunta.style.height = '';
        inputPregunta.style.height = Math.min(inputPregunta.scrollHeight, 110) + 'px';
        if (charCounter) {
            const len = (inputPregunta.value || '').length;
            charCounter.textContent = `${len} / 1000`;
            charCounter.style.color = len >= 950 ? '#fbbf24' : '#64748b';
        }
    }

    if (inputPregunta) {
        inputPregunta.addEventListener('input', function() {
            actualizarAlturaYContador();
            consultaFuePorVoz = false;
            sessionStorage.removeItem('voiceSearch');
        });
        inputPregunta.addEventListener('keydown', function(e) {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                if (form) {
                    form.requestSubmit ? form.requestSubmit() : form.dispatchEvent(new Event('submit', { cancelable: true }));
                }
            }
        });
        actualizarAlturaYContador();
    }

    document.querySelectorAll('.ia-quick-chip').forEach(chip => {
        chip.addEventListener('click', function() {
            const prompt = this.getAttribute('data-prompt') || '';
            if (!prompt || !inputPregunta) return;
            inputPregunta.value = prompt;
            actualizarAlturaYContador();
            consultaFuePorVoz = false;
            if (form) {
                form.requestSubmit ? form.requestSubmit() : form.dispatchEvent(new Event('submit', { cancelable: true }));
            }
        });
    });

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
                    child.style.transform = 'translateY(8px)';
                    child.style.transition = 'opacity 0.2s ease-out, transform 0.2s ease-out';
                    container.appendChild(child);
                    requestAnimationFrame(() => {
                        child.style.opacity = '1';
                        child.style.transform = 'translateY(0)';
                    });
                    scrollAlFondo();
                    idx++;
                    setTimeout(renderNextBlock, 50);
                } else {
                    ejecutarScriptsEnContenedor(container);
                    scrollAlFondo();
                    if (callback) callback();
                }
            }
            renderNextBlock();
        } else {
            container.innerHTML = htmlContent;
            ejecutarScriptsEnContenedor(container);
            scrollAlFondo();
            if (callback) callback();
        }
    }

    if (textoRespuesta && textoRespuesta.innerHTML.trim()) {
        ejecutarScriptsEnContenedor(textoRespuesta);
        scrollAlFondo();
    }

    if (form) {
        form.addEventListener('submit', async function(e) {
            e.preventDefault();
            const preguntaTxt = (inputPregunta ? inputPregunta.value : '').trim();
            if (!preguntaTxt) return;

            detenerLecturaVoz();

            if (emptyState) emptyState.style.display = 'none';

            const textoEnviado = preguntaTxt;
            const fuePorVoz = consultaFuePorVoz || sessionStorage.getItem('voiceSearch') === 'true';
            consultaFuePorVoz = false;
            sessionStorage.removeItem('voiceSearch');
            if (fuePorVoz) {
                desbloquearSintesisVoz();
            }
            if (inputPregunta) {
                inputPregunta.value = '';
                actualizarAlturaYContador();
                inputPregunta.blur();
            }
            if (btnEnviar) btnEnviar.disabled = true;

            if (chatThread) {
                const userBlock = document.createElement('div');
                userBlock.className = 'ia-msg-block ia-msg-user-block';
                userBlock.innerHTML =
                    '<div class="section-label text-right"><i class="fas fa-user-check me-1"></i> Tu consulta</div>' +
                    '<div class="query-display"></div>';
                userBlock.querySelector('.query-display').textContent = textoEnviado;
                chatThread.appendChild(userBlock);
            }

            let nuevoTextoResp = null;
            if (chatThread) {
                const prevResp = document.getElementById('texto-respuesta');
                if (prevResp) prevResp.removeAttribute('id');
                const prevBtnLeer = document.getElementById('btn-leer-respuesta-mobile');
                if (prevBtnLeer) prevBtnLeer.removeAttribute('id');

                const prevBtnCopiar = document.getElementById('btn-copiar-respuesta-mobile');
                if (prevBtnCopiar) prevBtnCopiar.removeAttribute('id');

                const aiBlock = document.createElement('div');
                aiBlock.className = 'ia-msg-block ia-msg-ai-block';
                aiBlock.innerHTML =
                    '<div class="ia-bubble-top">' +
                        '<div class="section-label mb-0"><i class="fas fa-bolt me-1"></i> Respuesta ASIC</div>' +
                        '<div class="d-flex align-items-center gap-1">' +
                            '<button type="button" class="ia-btn-listen btn-copy-bubble" id="btn-copiar-respuesta-mobile" style="display:none;">' +
                                '<i class="far fa-copy me-1"></i> Copiar' +
                            '</button>' +
                            '<button type="button" class="ia-btn-listen btn-listen-bubble" id="btn-leer-respuesta-mobile" style="display:none;">' +
                                '<i class="fas fa-volume-up me-1"></i> Escuchar' +
                            '</button>' +
                        '</div>' +
                    '</div>' +
                    '<div class="result-panel">' +
                        '<div id="texto-respuesta">' +
                            '<div class="ia-thinking-card">' +
                                '<div class="ia-thinking-dots"><span></span><span></span><span></span></div>' +
                                '<span>Analizando datos del hospital...</span>' +
                            '</div>' +
                        '</div>' +
                    '</div>';
                chatThread.appendChild(aiBlock);
                nuevoTextoResp = aiBlock.querySelector('#texto-respuesta');
                textoRespuesta = nuevoTextoResp;
            }

            scrollAlFondo();

            if (window.ASIC_Audio && audioHabilitado) {
                window.ASIC_Audio.play('aiSearch');
                window.ASIC_Audio.play('aiLoading');
            }

            try {
                const csrfToken = window.CSRF_TOKEN || document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
                const fd = new FormData();
                fd.append('pregunta', textoEnviado);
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
                if (btnEnviar) btnEnviar.disabled = false;

                if (!res.ok) {
                    throw new Error(`Error del servidor (Código ${res.status})`);
                }

                const data = await res.json();
                const htmlRes = data.respuesta || '<p>No se obtuvo respuesta del asistente.</p>';

                if (typeof data.historial_count !== 'undefined') {
                    actualizarBadgeMemoria(data.historial_count);
                }

                if (nuevoTextoResp) {
                    const aiBlockEl = nuevoTextoResp.closest('.ia-msg-ai-block');
                    const btnBubbleListen = aiBlockEl?.querySelector('.btn-listen-bubble');
                    const btnBubbleCopy = aiBlockEl?.querySelector('.btn-copy-bubble');

                    if (fuePorVoz && audioHabilitado) {
                        const textoParaVoz = limpiarTextoParaVoz(htmlRes);
                        if (textoParaVoz) {
                            reproducirTexto(textoParaVoz, false);
                        }
                    }

                    reproducirStreamingVisual(nuevoTextoResp, htmlRes, () => {
                        if (btnBubbleCopy) btnBubbleCopy.style.display = 'inline-flex';
                        if (btnBubbleListen) btnBubbleListen.style.display = 'inline-flex';
                        if (!fuePorVoz && window.ASIC_Audio && audioHabilitado) {
                            window.ASIC_Audio.play('aiResponse');
                        }
                    });
                }
            } catch (err) {
                stopCargaAudio();
                if (btnEnviar) btnEnviar.disabled = false;
                if (nuevoTextoResp) {
                    nuevoTextoResp.innerHTML =
                        '<div style="color:#f87171; padding:10px; border-left:3px solid #ef4444; background:rgba(239,68,68,0.1); border-radius:0 8px 8px 0;">' +
                        '<i class="fas fa-exclamation-triangle me-1"></i> ' + (err.message || 'Error al procesar la consulta.') +
                        '</div>';
                }
            }
        });
    }

    if (btnLimpiarMemoria) {
        btnLimpiarMemoria.addEventListener('click', async function() {
            detenerLecturaVoz();
            try {
                const csrfToken = window.CSRF_TOKEN || document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
                const fd = new FormData();
                fd.append('accion', 'limpiar_historial');
                fd.append('csrfmiddlewaretoken', csrfToken);
                const res = await fetch(window.location.href, {
                    method: 'POST',
                    headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrfToken },
                    body: fd
                });
                const data = await res.json();
                if (data.status === 'ok') {
                    actualizarBadgeMemoria(0);
                    if (chatThread) chatThread.innerHTML = '';
                    if (emptyState) emptyState.style.display = 'flex';
                    if (window.ASIC_Audio && audioHabilitado) window.ASIC_Audio.play('click');
                }
            } catch (err) {
                console.warn("Error limpiando memoria:", err);
            }
        });
    }

    if (btnAudioToggle) {
        btnAudioToggle.addEventListener('click', function() {
            audioHabilitado = !audioHabilitado;
            const icon = btnAudioToggle.querySelector('i');
            if (icon) {
                if (audioHabilitado) {
                    icon.className = 'fas fa-volume-up';
                    btnAudioToggle.style.color = '#cbd5e1';
                } else {
                    icon.className = 'fas fa-volume-mute text-danger';
                    detenerLecturaVoz();
                }
            }
        });
    }

    const MENSAJES_DICTADO = {
        'not-allowed': 'Debes autorizar el permiso de micrófono en tu teléfono o navegador para dictar.',
        'service-not-allowed': 'Este dispositivo tiene restringido el servicio de reconocimiento por voz.',
        'network': 'Error de red en el servicio de dictado. Verifica tu conexión.',
        'audio-capture': 'No se detectó un micrófono activo en este dispositivo.'
    };

    function prepararBotonDictado() {
        if (!btnMicrofono) return;
        const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRec) {
            btnMicrofono.style.display = 'none';
        }
    }

    function iniciarReconocimientoVoz() {
        if (reconociendo) {
            if (recognition) recognition.stop();
            return;
        }

        const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRec) {
            alert("Tu navegador o sistema Android actual no soporta dictado por voz directamente.");
            return;
        }

        try {
            recognition = new SpeechRec();
            recognition.lang = "es-VE";
            recognition.interimResults = false;
            recognition.maxAlternatives = 1;

            recognition.onstart = () => {
                reconociendo = true;
                if (window.ASIC_Audio && audioHabilitado) window.ASIC_Audio.play('click');
                if (btnMicrofono) {
                    btnMicrofono.classList.add('escuchando');
                    btnMicrofono.innerHTML = '<i class="fas fa-stop text-danger"></i>';
                    btnMicrofono.title = "Escuchando... Toca para detener";
                }
                if (micStatusHint) {
                    micStatusHint.classList.add('is-listening');
                    micStatusHint.innerHTML = '<i class="fas fa-microphone-lines me-1"></i> Escuchando tu voz... Habla ahora';
                }
            };

            recognition.onresult = (e) => {
                const transcript = e.results[0][0].transcript;
                if (!transcript || !transcript.trim()) return;

                if (inputPregunta) {
                    inputPregunta.value = transcript.trim();
                    actualizarAlturaYContador();
                }

                consultaFuePorVoz = true;
                sessionStorage.setItem('voiceSearch', 'true');

                setTimeout(() => {
                    if (form) {
                        form.requestSubmit ? form.requestSubmit() : form.dispatchEvent(new Event('submit', { cancelable: true }));
                    }
                }, 250);
            };

            recognition.onerror = (e) => {
                if (e.error !== 'no-speech' && e.error !== 'aborted') {
                    alert(MENSAJES_DICTADO[e.error] || `No se pudo iniciar el dictado (${e.error}).`);
                }
                resetMicUI();
            };

            recognition.onend = () => {
                resetMicUI();
            };

            recognition.start();
        } catch (e) {
            console.error("Error al arrancar reconocimiento de voz:", e);
            resetMicUI();
        }
    }

    function resetMicUI() {
        reconociendo = false;
        if (btnMicrofono) {
            btnMicrofono.classList.remove('escuchando');
            btnMicrofono.innerHTML = '<i class="fas fa-microphone"></i>';
            btnMicrofono.title = "Dictar por voz";
        }
        if (micStatusHint) {
            micStatusHint.classList.remove('is-listening');
            micStatusHint.innerHTML = '<i class="fas fa-circle-info me-1"></i> Toca el micrófono para consulta hablada';
        }
    }

    if (btnMicrofono) {
        prepararBotonDictado();
        btnMicrofono.addEventListener('click', function(e) {
            e.preventDefault();

            desbloquearSintesisVoz();
            iniciarReconocimientoVoz();
        });
    }

    function limpiarTextoParaVoz(textoHtml) {
        if (!textoHtml) return "";
        const temp = document.createElement('div');
        temp.innerHTML = textoHtml;

        temp.querySelectorAll('script, style, .mermaid, .mermaid-container, canvas, .ia-diagram-card, .chartjs-size-monitor').forEach(el => el.remove());

        temp.querySelectorAll('table').forEach(tabla => {
            const filas = tabla.querySelectorAll('tbody tr').length;
            const resumen = document.createTextNode(filas > 0 ? ` Se generó una tabla con ${filas} registros en pantalla. ` : ' ');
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

    function seleccionarVozEspanol() {
        if (!synth || !synth.getVoices) return null;
        const voces = synth.getVoices() || [];
        const preferencias = ['es-ve', 'es-419', 'es-us', 'es-mx', 'es-co', 'es-es'];
        for (const pref of preferencias) {
            const encontrada = voces.find(v => v.lang && v.lang.toLowerCase().replace('_', '-') === pref);
            if (encontrada) return encontrada;
        }
        return voces.find(v => v.lang && v.lang.toLowerCase().startsWith('es')) || null;
    }

    function dividirTextoEnFragmentos(texto, maxLen = 210) {
        const limpio = (texto || '').replace(/\s+/g, ' ').trim();
        if (!limpio) return [];
        if (limpio.length <= maxLen) return [limpio];

        const oraciones = limpio.match(/[^.!?;:\n]+[.!?;:]*/g) || [limpio];
        const fragmentos = [];
        let actual = '';
        for (const oracion of oraciones) {
            const parte = oracion.trim();
            if (!parte) continue;
            if ((actual + ' ' + parte).trim().length <= maxLen) {
                actual = (actual + ' ' + parte).trim();
            } else {
                if (actual) fragmentos.push(actual);
                if (parte.length <= maxLen) {
                    actual = parte;
                } else {
                    const palabras = parte.split(' ');
                    let trozo = '';
                    for (const palabra of palabras) {
                        if ((trozo + ' ' + palabra).trim().length <= maxLen) {
                            trozo = (trozo + ' ' + palabra).trim();
                        } else {
                            if (trozo) fragmentos.push(trozo);
                            trozo = palabra;
                        }
                    }
                    actual = trozo;
                }
            }
        }
        if (actual) fragmentos.push(actual);
        return fragmentos;
    }

    function reproducirTexto(textoLimpio, avisarSiNoHayVoz = false) {
        if (!textoLimpio || !textoLimpio.trim() || !synth) return;

        detenerLecturaVoz();

        const fragmentos = dividirTextoEnFragmentos(textoLimpio, 210);
        if (!fragmentos.length) return;

        const sesionLocal = ++ttsSesionId;
        ttsCola = fragmentos.slice();
        const vozOptima = seleccionarVozEspanol();

        function hablarSiguiente() {
            if (sesionLocal !== ttsSesionId) return;
            if (!ttsCola.length) {
                ttsUtteranceActual = null;
                mostrarLecturaActiva(false);
                return;
            }

            const fragmento = ttsCola.shift();
            const utterance = new SpeechSynthesisUtterance(fragmento);
            utterance.lang = (vozOptima && vozOptima.lang) ? vozOptima.lang : 'es-ES';
            if (vozOptima) utterance.voice = vozOptima;
            utterance.rate = 1.02;

            ttsUtteranceActual = utterance;

            utterance.onstart = () => {
                if (sesionLocal === ttsSesionId) mostrarLecturaActiva(true);
            };
            utterance.onend = () => {
                if (sesionLocal !== ttsSesionId) return;
                hablarSiguiente();
            };
            utterance.onerror = (e) => {
                if (sesionLocal !== ttsSesionId) return;
                ttsCola = [];
                ttsUtteranceActual = null;
                mostrarLecturaActiva(false);
                if (avisarSiNoHayVoz && e.error !== 'canceled' && e.error !== 'interrupted') {
                    alert('No se encontraron voces en español instaladas en este teléfono para lectura.');
                }
            };

            try {
                if (synth.paused && synth.resume) synth.resume();
                mostrarLecturaActiva(true);
                synth.speak(utterance);
            } catch (err) {
                ttsCola = [];
                ttsUtteranceActual = null;
                mostrarLecturaActiva(false);
            }
        }

        hablarSiguiente();
    }

    function detenerLecturaVoz() {
        ttsSesionId++;
        ttsCola = [];
        ttsUtteranceActual = null;
        if (synth && (synth.speaking || synth.pending)) {
            synth.cancel();
        }
        if (keepAliveTTSInterval) clearInterval(keepAliveTTSInterval);
        mostrarLecturaActiva(false);
    }

    function mostrarLecturaActiva(activa) {
        if (readingIndicator) {
            readingIndicator.style.setProperty('display', activa ? 'flex' : 'none', 'important');
        }
        const btnActual = document.getElementById('btn-leer-respuesta-mobile');
        if (btnActual) {
            if (activa) {
                btnActual.innerHTML = '<i class="fas fa-stop text-danger me-1"></i> Detener';
                btnActual.style.color = '#ef4444';
                btnActual.style.borderColor = '#ef4444';
            } else {
                btnActual.innerHTML = '<i class="fas fa-volume-up me-1"></i> Escuchar';
                btnActual.style.color = '';
                btnActual.style.borderColor = '';
            }
        }
    }

    if (btnDetenerVoz) {
        btnDetenerVoz.addEventListener('click', function(e) {
            e.preventDefault();
            detenerLecturaVoz();
        });
    }

    window.ejecutarConfirmacionIA = async function(btn) {
        if (!btn || btn.disabled) return;
        const token = btn.getAttribute('data-token') || '';
        const parent = btn.parentElement;
        if (parent) {
            parent.querySelectorAll('button').forEach(b => b.disabled = true);
        }
        btn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i> Guardando...';

        try {
            const csrfToken = window.CSRF_TOKEN || document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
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

            if (!res.ok) {
                const errData = await res.json().catch(() => ({}));
                throw new Error(errData.mensaje || `Error (${res.status})`);
            }

            const data = await res.json();
            const htmlRes = data.resultado_html || data.respuesta || "Operación procesada con éxito.";
            if (typeof data.historial_count !== 'undefined') {
                actualizarBadgeMemoria(data.historial_count);
            }
            const targetResp = btn.closest('.result-panel')?.querySelector('div') || document.getElementById('texto-respuesta');
            if (targetResp) {
                reproducirStreamingVisual(targetResp, htmlRes, () => {
                    if (window.ASIC_Audio && audioHabilitado) window.ASIC_Audio.play('aiResponse');
                });
            }
        } catch (err) {
            if (btn) btn.innerHTML = '<i class="fas fa-exclamation-circle me-2"></i> Error';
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

        try {
            const csrfToken = window.CSRF_TOKEN || document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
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

            const data = await res.json();
            const htmlRes = data.resultado_html || data.respuesta || "Operación cancelada.";
            if (typeof data.historial_count !== 'undefined') {
                actualizarBadgeMemoria(data.historial_count);
            }
            const targetResp = btn.closest('.result-panel')?.querySelector('div') || document.getElementById('texto-respuesta');
            if (targetResp) {
                reproducirStreamingVisual(targetResp, htmlRes);
            }
        } catch (err) {
            alert(err.message);
        }
    };

    document.addEventListener('click', function(e) {
        const btnCopy = e.target.closest('.btn-copy-bubble, #btn-copiar-respuesta-mobile');
        if (btnCopy) {
            e.preventDefault();
            const block = btnCopy.closest('.ia-msg-ai-block');
            const panel = block ? block.querySelector('.result-panel') : document.getElementById('texto-respuesta');
            const texto = panel ? limpiarTextoParaVoz(panel.innerHTML) : '';
            if (texto && navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(texto).then(() => {
                    const prevHtml = btnCopy.innerHTML;
                    btnCopy.innerHTML = '<i class="fas fa-check me-1"></i> Copiado';
                    setTimeout(() => { btnCopy.innerHTML = prevHtml; }, 1600);
                }).catch(() => {});
            }
            return;
        }

        const btnListen = e.target.closest('.btn-listen-bubble, #btn-leer-respuesta-mobile');
        if (btnListen) {
            e.preventDefault();
            if (synth && (synth.speaking || ttsCola.length > 0)) {
                detenerLecturaVoz();
            } else {
                const block = btnListen.closest('.ia-msg-ai-block');
                const panel = block ? block.querySelector('.result-panel') : document.getElementById('texto-respuesta');
                if (panel) {
                    reproducirTexto(limpiarTextoParaVoz(panel.innerHTML), true);
                }
            }
            return;
        }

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
        }
    });
});

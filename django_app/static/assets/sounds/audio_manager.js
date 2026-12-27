/**
 * ==============================================================================
 * SISTEMA ASIC - GESTIÓN INTEGRAL HOSPITALARIA Y TALENTO HUMANO
 * AUDIO MANAGER UNIFICADO (ASIC_Audio)
 * ==============================================================================
 * Manejador centralizado de sonido para la interfaz del sistema ASIC.
 * Provee compatibilidad retroactiva completa con todos los identificadores históricos
 * y nombres semánticos, usando síntesis procedural mediante Web Audio API para
 * garantizar funcionamiento 100% offline sin dependencias externas ni errores 404.
 */

(function (window) {
    'use strict';

    // Contexto Web Audio API
    var AudioContextClass = window.AudioContext || window.webkitAudioContext;
    var audioCtx = null;
    var isMuted = false;
    var masterVolume = 0.8;
    window.audioUnlocked = false;

    function getAudioContext() {
        if (!audioCtx && AudioContextClass) {
            try {
                audioCtx = new AudioContextClass();
            } catch (e) {
                console.warn('[ASIC Audio] No se pudo inicializar AudioContext:', e);
            }
        }
        return audioCtx;
    }

    // Desbloqueo universal con el primer gesto del usuario
    function desbloquearAudio() {
        var ctx = getAudioContext();
        if (ctx) {
            if (ctx.state === 'suspended') {
                ctx.resume().then(function () {
                    window.audioUnlocked = true;
                    if (window._pendingNotificationSound) {
                        window._pendingNotificationSound = false;
                        ASIC_Audio.play('notification');
                    }
                }).catch(function () {});
            } else {
                window.audioUnlocked = true;
                if (window._pendingNotificationSound) {
                    window._pendingNotificationSound = false;
                    ASIC_Audio.play('notification');
                }
            }
        }
        ['click', 'touchstart', 'keydown'].forEach(function (evt) {
            document.removeEventListener(evt, desbloquearAudio, true);
        });
    }

    ['click', 'touchstart', 'keydown'].forEach(function (evt) {
        document.addEventListener(evt, desbloquearAudio, { once: false, capture: true, passive: true });
    });

    // Detección reactiva de entorno móvil
    var isMobileEnv = (typeof window !== 'undefined') && (
        (window.innerWidth <= 768) || 
        /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini|Mobile/i.test(navigator.userAgent) ||
        (document.cookie.indexOf('is_mobile_device=1') !== -1)
    );

    // Rutas a los archivos de audio físicos en static/assets/sounds/
    var SOUND_FILES = {
        'home': isMobileEnv ? null : '/static/assets/sounds/inicio.mp3',
        'supportDesktop': '/static/assets/sounds/contacto.mp3',
        'supportMobile': '/static/assets/sounds/contactanos.mp3',
        'desktopWelcome': '/static/assets/sounds/menu.mp3',
        'publicWelcome': isMobileEnv ? '/static/assets/sounds/publicomobile.mp3' : '/static/assets/sounds/menu.mp3',
        'adminWelcome': isMobileEnv ? '/static/assets/sounds/adminmobile.mp3' : '/static/assets/sounds/menu.mp3',
        'menu': isMobileEnv ? '/static/assets/sounds/adminmobile.mp3' : '/static/assets/sounds/menu.mp3',
        'aiSearch': '/static/assets/sounds/botonai.mp3',
        'adminmobile': '/static/assets/sounds/adminmobile.mp3',
        'publicomobile': '/static/assets/sounds/publicomobile.mp3',
        'supervisormobile': '/static/assets/sounds/publicomobile.mp3'
    };

    // Cache de elementos de audio HTML5
    var audioElements = {};

    function getAudioElement(canonical) {
        var src = SOUND_FILES[canonical];
        if (!src) return null;
        if (!audioElements[canonical]) {
            try {
                var a = new Audio(src);
                a.preload = 'auto';
                audioElements[canonical] = a;
            } catch (e) {
                console.warn('[ASIC Audio] Error instanciando Audio para ' + canonical, e);
                return null;
            }
        }
        return audioElements[canonical];
    }

    // Mapeo semántico de nombres y alias históricos
    var ALIAS_MAP = {
        // Semánticos actuales
        'desktopWelcome': 'desktopWelcome',
        'adminWelcome': isMobileEnv ? 'adminmobile' : 'adminWelcome',
        'publicWelcome': isMobileEnv ? 'publicomobile' : 'publicWelcome',
        'supportDesktop': 'supportDesktop',
        'supportMobile': 'supportMobile',
        'home': 'home',
        'login': 'login',
        'warning': 'warning',
        'notification': 'notification',
        'aiSearch': 'aiSearch',
        'aiLoading': 'aiLoading',
        'aiResponse': 'aiResponse',
        'click': 'click',
        'menu': isMobileEnv ? 'adminmobile' : 'menu',
        'adminmobile': 'adminmobile',
        'administradormobile': 'adminmobile',
        'publicomobile': 'publicomobile',
        'publcomoble': 'publicomobile',
        'supervisormobile': 'supervisormobile',

        // Alias históricos (mapping.txt / código legado)
        'JEJEJE': isMobileEnv ? 'adminmobile' : 'adminWelcome',
        'audioHijo': isMobileEnv ? 'adminmobile' : 'adminWelcome',
        'JAJAJA': isMobileEnv ? 'publicomobile' : 'publicomobile',
        'contacto': 'supportDesktop',
        'contactanos': 'supportMobile',
        'JIJIJI': 'supportMobile',
        'inicio': 'home',
        'audioBienvenida': 'home',
        'grupos': 'login',
        'loginSound': 'login',
        'nojoda': 'warning',
        'audio': 'warning',
        'suavemente': 'notification',
        'notificacion': 'notification',
        'alerta': 'notification',
        'alert': 'notification',
        'campanilla': 'notification',
        'botonai': 'aiSearch',
        'sonidoBoton': 'aiSearch',
        'cargui': 'aiLoading',
        'papi': 'aiResponse',
        'toque': 'click',
        'adminMobile': 'adminmobile',
        'administradorMobile': 'adminmobile',
        'publicoMobile': 'publicomobile',
        'supervisorMobile': 'supervisormobile'
    };

    // Almacenamiento de instancias activas para control de loop, pause y stop
    var activeSources = {};

    /**
     * Síntesis sonora procedural Web Audio API para cada efecto
     */
    function generarTono(ctx, canonicalName, options) {
        options = options || {};
        var now = ctx.currentTime;
        var masterGain = ctx.createGain();
        var vol = isMuted ? 0 : (masterVolume * (options.volume !== undefined ? options.volume : 1.0));
        masterGain.gain.setValueAtTime(vol, now);
        masterGain.connect(ctx.destination);

        var nodes = [];

        switch (canonicalName) {
            case 'click': {
                // Click táctil sutil y limpio (40ms)
                var osc = ctx.createOscillator();
                var gain = ctx.createGain();
                osc.type = 'sine';
                osc.frequency.setValueAtTime(900, now);
                osc.frequency.exponentialRampToValueAtTime(300, now + 0.04);
                gain.gain.setValueAtTime(0.2, now);
                gain.gain.exponentialRampToValueAtTime(0.001, now + 0.04);
                osc.connect(gain);
                gain.connect(masterGain);
                osc.start(now);
                osc.stop(now + 0.045);
                nodes.push(osc);
                break;
            }

            case 'notification': {
                // Campanilla celestial moderna y dulce (D5 -> G5 -> C6 con armónico cristalino)
                var notes = [
                    { f: 587.33, offset: 0.00, dur: 0.28, vol: 0.22 }, // Re (D5)
                    { f: 783.99, offset: 0.08, dur: 0.32, vol: 0.24 }, // Sol (G5)
                    { f: 1046.50, offset: 0.16, dur: 0.55, vol: 0.26 }  // Do (C6)
                ];

                notes.forEach(function (n) {
                    var tStart = now + n.offset;
                    var tEnd = tStart + n.dur;

                    // 1. Tono fundamental seno ultra suave y redondeado
                    var osc = ctx.createOscillator();
                    var gain = ctx.createGain();
                    osc.type = 'sine';
                    osc.frequency.setValueAtTime(n.f, tStart);

                    gain.gain.setValueAtTime(0.0001, tStart);
                    gain.gain.exponentialRampToValueAtTime(n.vol, tStart + 0.012);
                    gain.gain.exponentialRampToValueAtTime(0.0001, tEnd);

                    osc.connect(gain);
                    gain.connect(masterGain);
                    osc.start(tStart);
                    osc.stop(tEnd);
                    nodes.push(osc);

                    // 2. Sobretono armónico de cristal (2.76x) para toque de campana suave
                    var overtone = ctx.createOscillator();
                    var overGain = ctx.createGain();
                    overtone.type = 'sine';
                    overtone.frequency.setValueAtTime(n.f * 2.76, tStart);

                    overGain.gain.setValueAtTime(0.0001, tStart);
                    overGain.gain.exponentialRampToValueAtTime(n.vol * 0.18, tStart + 0.008);
                    overGain.gain.exponentialRampToValueAtTime(0.0001, tStart + 0.09);

                    overtone.connect(overGain);
                    overGain.connect(masterGain);
                    overtone.start(tStart);
                    overtone.stop(tStart + 0.10);
                    nodes.push(overtone);
                });
                break;
            }

            case 'aiSearch': {
                // Blip tecnológico futurista
                var osc = ctx.createOscillator();
                var g = ctx.createGain();
                osc.type = 'sine';
                osc.frequency.setValueAtTime(587.33, now);
                osc.frequency.exponentialRampToValueAtTime(1174.66, now + 0.12);
                g.gain.setValueAtTime(0.2, now);
                g.gain.exponentialRampToValueAtTime(0.0001, now + 0.14);
                osc.connect(g);
                g.connect(masterGain);
                osc.start(now);
                osc.stop(now + 0.15);
                nodes.push(osc);
                break;
            }

            case 'aiResponse': {
                // Acorde de respuesta lista (E5 -> B5 -> E6)
                [
                    { f: 659.25, offset: 0.0, dur: 0.25 },
                    { f: 987.77, offset: 0.08, dur: 0.3 },
                    { f: 1318.51, offset: 0.16, dur: 0.45 }
                ].forEach(function (note) {
                    var osc = ctx.createOscillator();
                    var g = ctx.createGain();
                    osc.type = 'sine';
                    osc.frequency.setValueAtTime(note.f, now + note.offset);
                    g.gain.setValueAtTime(0.2, now + note.offset);
                    g.gain.exponentialRampToValueAtTime(0.0001, now + note.offset + note.dur);
                    osc.connect(g);
                    g.connect(masterGain);
                    osc.start(now + note.offset);
                    osc.stop(now + note.offset + note.dur);
                    nodes.push(osc);
                });
                break;
            }

            case 'aiLoading': {
                // Tono de respiración pulsante suave (loopable)
                var osc1 = ctx.createOscillator();
                var osc2 = ctx.createOscillator();
                var lfo = ctx.createOscillator();
                var lfoGain = ctx.createGain();
                var g = ctx.createGain();

                osc1.type = 'sine';
                osc1.frequency.setValueAtTime(440, now);
                osc2.type = 'sine';
                osc2.frequency.setValueAtTime(554.37, now);

                lfo.type = 'sine';
                lfo.frequency.setValueAtTime(2.0, now); // 2 Hz pulsos

                lfoGain.gain.setValueAtTime(0.1, now);
                lfo.connect(lfoGain.gain);

                g.gain.setValueAtTime(0.12, now);

                osc1.connect(g);
                osc2.connect(g);
                g.connect(masterGain);

                osc1.start(now);
                osc2.start(now);
                lfo.start(now);

                nodes.push(osc1, osc2, lfo);

                // Si no está en modo bucle continuo, detener tras 1.5s
                if (!options.loop) {
                    g.gain.setValueAtTime(0.12, now + 1.2);
                    g.gain.exponentialRampToValueAtTime(0.0001, now + 1.5);
                    osc1.stop(now + 1.5);
                    osc2.stop(now + 1.5);
                    lfo.stop(now + 1.5);
                }
                break;
            }

            case 'warning': {
                // Doble tono suave de alerta (A4 -> F4)
                [
                    { f: 440, offset: 0.0, dur: 0.16 },
                    { f: 349.23, offset: 0.18, dur: 0.28 }
                ].forEach(function (tone) {
                    var osc = ctx.createOscillator();
                    var g = ctx.createGain();
                    osc.type = 'sawtooth';
                    // Filtro paso bajo para suavizar el timbre
                    var filter = ctx.createBiquadFilter();
                    filter.type = 'lowpass';
                    filter.frequency.setValueAtTime(800, now + tone.offset);

                    osc.frequency.setValueAtTime(tone.f, now + tone.offset);
                    g.gain.setValueAtTime(0.2, now + tone.offset);
                    g.gain.exponentialRampToValueAtTime(0.0001, now + tone.offset + tone.dur);

                    osc.connect(filter);
                    filter.connect(g);
                    g.connect(masterGain);

                    osc.start(now + tone.offset);
                    osc.stop(now + tone.offset + tone.dur);
                    nodes.push(osc);
                });
                break;
            }

            case 'login': {
                // Acorde de éxito de autenticación (C Mayor alegre)
                [
                    { f: 523.25, offset: 0.0, dur: 0.2 },
                    { f: 659.25, offset: 0.1, dur: 0.2 },
                    { f: 783.99, offset: 0.2, dur: 0.4 }
                ].forEach(function (note) {
                    var osc = ctx.createOscillator();
                    var g = ctx.createGain();
                    osc.type = 'triangle';
                    osc.frequency.setValueAtTime(note.f, now + note.offset);
                    g.gain.setValueAtTime(0.25, now + note.offset);
                    g.gain.exponentialRampToValueAtTime(0.0001, now + note.offset + note.dur);
                    osc.connect(g);
                    g.connect(masterGain);
                    osc.start(now + note.offset);
                    osc.stop(now + note.offset + note.dur);
                    nodes.push(osc);
                });
                break;
            }

            case 'home':
            case 'desktopWelcome':
            case 'adminWelcome':
            case 'publicWelcome':
            case 'menu':
            case 'adminmobile':
            case 'supervisormobile': {
                // Acorde cálido de bienvenida hospitalaria
                var chord = [523.25, 659.25, 783.99, 1046.50];
                chord.forEach(function (f, idx) {
                    var osc = ctx.createOscillator();
                    var g = ctx.createGain();
                    osc.type = 'sine';
                    var startT = now + (idx * 0.07);
                    osc.frequency.setValueAtTime(f, startT);
                    g.gain.setValueAtTime(0.2, startT);
                    g.gain.exponentialRampToValueAtTime(0.0001, startT + 0.6);
                    osc.connect(g);
                    g.connect(masterGain);
                    osc.start(startT);
                    osc.stop(startT + 0.65);
                    nodes.push(osc);
                });
                break;
            }

            case 'supportDesktop':
            case 'supportMobile':
            default: {
                // Tono cálido de atención o soporte (campanilla 880Hz -> 1100Hz)
                var osc = ctx.createOscillator();
                var g = ctx.createGain();
                osc.type = 'sine';
                osc.frequency.setValueAtTime(880, now);
                osc.frequency.exponentialRampToValueAtTime(1108.73, now + 0.18);
                g.gain.setValueAtTime(0.2, now);
                g.gain.exponentialRampToValueAtTime(0.0001, now + 0.4);
                osc.connect(g);
                g.connect(masterGain);
                osc.start(now);
                osc.stop(now + 0.45);
                nodes.push(osc);
                break;
            }
        }

        return {
            nodes: nodes,
            gainNode: masterGain,
            stop: function () {
                nodes.forEach(function (node) {
                    try { node.stop(); } catch (e) {}
                });
            }
        };
    }

    /**
     * Construcción de la biblioteca para compatibilidad con accesos tipo:
     * window.ASIC_Audio.library.aiLoading.pause()
     * window.ASIC_Audio.library.aiLoading.currentTime = 0
     * window.ASIC_Audio.library.aiLoading.loop = true
     */
    var library = {};
    var canonicalKeys = [
        'desktopWelcome', 'adminWelcome', 'publicWelcome', 'supportDesktop',
        'supportMobile', 'home', 'login', 'warning', 'notification',
        'aiSearch', 'aiLoading', 'aiResponse', 'click', 'menu',
        'adminmobile', 'publicomobile', 'supervisormobile'
    ];

    canonicalKeys.forEach(function (key) {
        var item = {
            name: key,
            loop: false,
            currentTime: 0,
            volume: 1.0,
            muted: false,
            play: function () {
                return ASIC_Audio.play(key);
            },
            pause: function () {
                ASIC_Audio.pause(key);
            },
            stop: function () {
                ASIC_Audio.stop(key);
            }
        };
        library[key] = item;
    });

    /**
     * Objeto principal ASIC_Audio
     */
    var ASIC_Audio = {
        version: '2.5.0-offline',
        library: library,

        /**
         * Reproduce un sonido según su identificador semántico o alias histórico.
         * Prioriza los archivos de audio físicos en /static/assets/sounds/ y mantiene
         * síntesis Web Audio como fallback transparente.
         * Devuelve una Promesa para compatibilidad con .then() y .catch().
         */
        play: function (soundKey) {
            // Modo óptimo: los archivos existen, pero no se cargan ni se reproducen.
            if (window.ASIC_SIN_SONIDO) return Promise.resolve();
            return new Promise(function (resolve, reject) {
                var canonical = ALIAS_MAP[soundKey] || soundKey;
                var libItem = library[canonical] || {};
                var effectiveVol = isMuted ? 0 : Math.max(0, Math.min(1, masterVolume * (libItem.volume !== undefined ? libItem.volume : 1.0)));

                // 1. Si existe archivo de audio físico (y no es síntesis procedural pura como 'notification'), reproducirlo con HTMLAudioElement
                var audioElement = (canonical !== 'notification') ? getAudioElement(canonical) : null;
                if (audioElement) {
                    try {
                        audioElement.pause();
                        audioElement.currentTime = 0;
                        audioElement.volume = effectiveVol;
                        audioElement.loop = Boolean(libItem.loop);

                        var p = audioElement.play();
                        if (p !== undefined) {
                            p.then(function () {
                                resolve();
                            }).catch(function (err) {
                                if (err && err.name === 'NotAllowedError') {
                                    // Bloqueo de Autoplay por política de navegador
                                    reject(err);
                                } else {
                                    resolve();
                                }
                            });
                        } else {
                            resolve();
                        }
                        return;
                    } catch (err) {
                        resolve();
                        return;
                    }
                }

                // 2. Para notificaciones y efectos procedurales, usar síntesis Web Audio API
                var ctx = getAudioContext();
                if (ctx) {
                    var reproducirSintesis = function () {
                        try {
                            var tone = generarTono(ctx, canonical, {
                                volume: effectiveVol,
                                loop: Boolean(libItem.loop)
                            });
                            activeSources[canonical] = tone;
                            resolve();
                        } catch (e) {
                            resolve();
                        }
                    };

                    if (ctx.state === 'suspended') {
                        ctx.resume().then(reproducirSintesis).catch(function () {
                            // Si el navegador bloqueó por falta de interacción previa del usuario
                            if (canonical === 'notification') {
                                window._pendingNotificationSound = true;
                            }
                            resolve();
                        });
                    } else {
                        reproducirSintesis();
                    }
                    return;
                }

                resolve();
            });
        },

        /**
         * Detiene un sonido activo y resetea su posición
         */
        stop: function (soundKey) {
            if (!soundKey) {
                // Detener todos los sonidos activos
                Object.keys(activeSources).forEach(function (k) {
                    try { activeSources[k].stop(); } catch (e) {}
                    delete activeSources[k];
                });
                Object.keys(audioElements).forEach(function (k) {
                    try {
                        audioElements[k].pause();
                        audioElements[k].currentTime = 0;
                    } catch (e) {}
                });
                return;
            }
            var canonical = ALIAS_MAP[soundKey] || soundKey;
            if (activeSources[canonical]) {
                try { activeSources[canonical].stop(); } catch (e) {}
                delete activeSources[canonical];
            }
            if (audioElements[canonical]) {
                try {
                    audioElements[canonical].pause();
                    audioElements[canonical].currentTime = 0;
                } catch (e) {}
            }
            if (library[canonical]) {
                library[canonical].currentTime = 0;
            }
        },

        /**
         * Pausa un sonido activo
         */
        pause: function (soundKey) {
            if (!soundKey) {
                this.stop();
                return;
            }
            var canonical = ALIAS_MAP[soundKey] || soundKey;
            if (activeSources[canonical]) {
                try { activeSources[canonical].stop(); } catch (e) {}
                delete activeSources[canonical];
            }
            if (audioElements[canonical]) {
                try {
                    audioElements[canonical].pause();
                } catch (e) {}
            }
        },

        /**
         * Ajusta el volumen maestro (0.0 a 1.0)
         */
        setVolume: function (vol) {
            masterVolume = Math.max(0, Math.min(1, parseFloat(vol) || 0));
            Object.keys(audioElements).forEach(function (k) {
                try {
                    audioElements[k].volume = isMuted ? 0 : masterVolume;
                } catch (e) {}
            });
        },

        /**
         * Silencia todos los sonidos
         */
        mute: function () {
            isMuted = true;
            Object.keys(audioElements).forEach(function (k) {
                try {
                    audioElements[k].muted = true;
                } catch (e) {}
            });
        },

        /**
         * Restaura los sonidos
         */
        unmute: function () {
            isMuted = false;
            Object.keys(audioElements).forEach(function (k) {
                try {
                    audioElements[k].muted = false;
                    audioElements[k].volume = masterVolume;
                } catch (e) {}
            });
        }
    };

    // Exportar al entorno global
    window.ASIC_Audio = ASIC_Audio;
    window.audioUnlocked = window.audioUnlocked || false;

})(typeof window !== 'undefined' ? window : this);


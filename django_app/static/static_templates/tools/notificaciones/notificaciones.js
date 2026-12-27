(function () {
    var DURACION = 4500;
    var SALIDA_MS = 300;
    var MAXIMO_VISIBLES = 3;
    var ICONOS = {
        success: 'fa-check-circle',
        error: 'fa-exclamation-circle',
        warning: 'fa-exclamation-triangle',
        info: 'fa-info-circle'
    };

    var EMOJIS = /^[\s\u2600-\u27BF\uFE0F\u{1F300}-\u{1FAFF}]+|[\s\u2600-\u27BF\uFE0F\u{1F300}-\u{1FAFF}]+$/gu;
    function sinEmoji(texto) {
        return String(texto || '').replace(EMOJIS, '');
    }

    function normalizarTipo(tipo) {
        var t = String(tipo || 'info').split(' ').pop();
        if (t === 'danger') return 'error';
        return ICONOS[t] ? t : 'info';
    }

    var PATRONES = {
        success: [40],
        info: [40],
        warning: [70, 50, 70],
        error: [120, 60, 120]
    };
    var vibracionPendiente = null;

    function vibrar(tipo) {
        if (!navigator.vibrate) return;
        var patron = PATRONES[normalizarTipo(tipo)];

        if (navigator.userActivation && !navigator.userActivation.hasBeenActive) {
            vibracionPendiente = patron;
            setTimeout(function () { vibracionPendiente = null; }, DURACION);
            return;
        }
        try {
            navigator.vibrate(patron);
        } catch (e) {}
    }
    window.ASIC_vibrar = vibrar;

    function activarVibracionPendiente() {
        if (vibracionPendiente && navigator.vibrate) {
            try {
                if (!navigator.userActivation || navigator.userActivation.hasBeenActive) {
                    navigator.vibrate(vibracionPendiente);
                }
            } catch (e) {}
        }
        vibracionPendiente = null;
    }

    document.addEventListener('click', activarVibracionPendiente, { passive: true });
    document.addEventListener('touchend', activarVibracionPendiente, { passive: true });

    function contenedor() {
        var c = document.getElementById('django-global-toasts');
        if (!c) {
            c = document.createElement('div');
            c.id = 'django-global-toasts';
            c.className = 'django-global-toast-container';
            document.body.appendChild(c);
        }
        return c;
    }

    function cerrar(el) {
        if (!el || el.dataset.cerrando) return;
        el.dataset.cerrando = '1';
        el.classList.add('custom-toast-saliendo');
        setTimeout(function () { el.remove(); }, SALIDA_MS);
    }

    function activar(el, duracion) {
        var ms = duracion || DURACION;
        var barra = el.querySelector('.toast-progress-bar');
        if (barra) barra.style.animationDuration = ms + 'ms';
        var boton = el.querySelector('.toast-close-btn');
        if (boton) boton.addEventListener('click', function (e) {
            e.preventDefault();
            e.stopPropagation();
            cerrar(el);
        });

        if (window.matchMedia && window.matchMedia('(pointer: coarse)').matches) {
            el.addEventListener('click', function () { cerrar(el); });
        }
        setTimeout(function () { cerrar(el); }, ms);
    }

    function crear(tipo, titulo, mensaje, duracion, html, sinVibrar) {
        var t = normalizarTipo(tipo);
        var el = document.createElement('div');
        el.className = 'custom-toast custom-toast-' + t;
        el.setAttribute('role', 'alert');

        var contenido = document.createElement('div');
        contenido.className = 'toast-content';
        var icono = document.createElement('i');
        icono.className = 'fas ' + ICONOS[t] + ' toast-icon';
        contenido.appendChild(icono);

        var texto = document.createElement('div');
        texto.className = 'toast-text';
        if (titulo) {
            var fuerte = document.createElement('strong');
            fuerte.className = 'toast-title';
            fuerte.textContent = sinEmoji(titulo);
            texto.appendChild(fuerte);
        }
        var cuerpo = document.createElement('span');
        if (html) cuerpo.innerHTML = html;
        else cuerpo.textContent = sinEmoji(mensaje);
        texto.appendChild(cuerpo);
        contenido.appendChild(texto);
        el.appendChild(contenido);

        var boton = document.createElement('button');
        boton.type = 'button';
        boton.className = 'toast-close-btn';
        boton.setAttribute('aria-label', 'Cerrar');
        boton.title = 'Cerrar notificación';
        boton.innerHTML = '&times;';
        el.appendChild(boton);

        var barra = document.createElement('div');
        barra.className = 'toast-progress-bar';
        el.appendChild(barra);

        var caja = contenedor();
        caja.appendChild(el);
        var abiertos = caja.querySelectorAll('.custom-toast:not([data-cerrando])');
        for (var i = 0; i < abiertos.length - MAXIMO_VISIBLES; i++) cerrar(abiertos[i]);
        activar(el, duracion);
        if (!sinVibrar) vibrar(t);

        var registro = { tipo: t, titulo: titulo || '', mensaje: mensaje || '', html: html || '', vence: Date.now() + (duracion || DURACION) };
        avisosActivos.push(registro);
        setTimeout(function () {
            avisosActivos = avisosActivos.filter(function (a) { return a !== registro; });
        }, duracion || DURACION);
    }

    var avisosActivos = [];
    var CLAVE_AVISOS = 'asic_avisos_pendientes';

    window.addEventListener('pagehide', function () {
        try {
            if (avisosActivos.length) sessionStorage.setItem(CLAVE_AVISOS, JSON.stringify(avisosActivos));
        } catch (err) {}
    });

    function recuperarAvisos() {
        var guardados = null;
        try {
            guardados = JSON.parse(sessionStorage.getItem(CLAVE_AVISOS) || 'null');
            sessionStorage.removeItem(CLAVE_AVISOS);
        } catch (err) {}

        (guardados || []).forEach(function (a) {
            var resta = a.vence - Date.now();
            if (resta > 500) crear(a.tipo, a.titulo, a.mensaje, resta, a.html, true);
        });
    }

    window.showToast = function (tipo, titulo, mensaje, duracion) {
        crear(tipo, titulo, mensaje, duracion);
    };
    window.avisar = function (mensaje, tipo) {
        crear(tipo, '', mensaje);
    };
    window.alert = function (mensaje) {
        var texto = sinEmoji(mensaje);
        var tipo = /exitosa|correctamente|con éxito/i.test(texto) ? 'success'
            : /error|fallo|no se pudo/i.test(texto) ? 'error' : 'warning';
        crear(tipo, '', texto);
    };

    function esDialogo(o) {
        var h = o.html ? String(o.html) : '';
        return Boolean(
            o.showCancelButton || o.showDenyButton || o.input || o.isModal === true ||
            o.allowOutsideClick === false || o.showLoaderOnConfirm ||
            /<input|<select|<form|<button|<table|border-top/.test(h)
        );
    }

    function adaptarSwal() {
        if (typeof Swal === 'undefined' || Swal._asicAdaptado) return;
        var fireOriginal = Swal.fire.bind(Swal);
        var mixinOriginal = Swal.mixin.bind(Swal);

        Swal.fire = function () {
            var a = arguments;
            var o = (a.length === 1 && a[0] && typeof a[0] === 'object')
                ? a[0]
                : { title: a[0], text: a[1], icon: a[2] };
            if (esDialogo(o)) {
                vibrar(o.icon || 'warning');
                return fireOriginal.apply(null, a);
            }
            crear(o.icon, o.title, o.text, o.timer, o.html);
            return Promise.resolve({ isConfirmed: false, isDenied: false, isDismissed: true, dismiss: 'timer' });
        };
        Swal.mixin = function (base) {
            if (!base || !base.toast) return mixinOriginal(base);
            return { fire: function (o) { return Swal.fire(Object.assign({}, base, o)); } };
        };
        Swal._asicAdaptado = true;
    }

    document.addEventListener('click', function (e) {
        var enlace = e.target.closest ? e.target.closest('.btn-validar-servicio') : null;
        if (!enlace) return;
        e.preventDefault();
        e.stopPropagation();
        fetch(enlace.href, { headers: { 'X-Requested-With': 'XMLHttpRequest' }, credentials: 'same-origin' })
            .then(function (r) { return r.json(); })
            .then(function (d) {
                if (d.completo) window.location.href = d.url;
                else window.showToast('warning', 'Falta configuración', d.mensaje, 6000);
            })
            .catch(function () { window.location.href = enlace.href; });
    }, true);

    function iniciar() {
        adaptarSwal();
        var existentes = document.querySelectorAll('#django-global-toasts .custom-toast');
        existentes.forEach(function (el) {
            var cuerpo = el.querySelector('.toast-text span');
            if (cuerpo && !cuerpo.children.length) cuerpo.textContent = sinEmoji(cuerpo.textContent);
            activar(el);
        });
        if (existentes.length) {
            var primero = existentes[0].className.match(/custom-toast-(\w+)/);
            vibrar(primero ? primero[1] : 'info');
            if (window.ASIC_Audio && window.ASIC_Audio.play) {
                try { window.ASIC_Audio.play('notification'); } catch (err) {}
            }
        }
        recuperarAvisos();

        if (window.jQuery) {
            window.jQuery(document).on('show.bs.modal', '.modal', function () {
                if (this.parentNode !== document.body && !this.closest('form')) {
                    document.body.appendChild(this);
                }
            });
        }
    }

    adaptarSwal();
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', iniciar);
    } else {
        iniciar();
    }
})();

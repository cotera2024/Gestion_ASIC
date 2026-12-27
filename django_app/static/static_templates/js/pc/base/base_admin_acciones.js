(function () {
    'use strict';

    function asegurarEstilosModal() {
        if (document.getElementById('asic-modal-dialog-styles')) return;
        var st = document.createElement('style');
        st.id = 'asic-modal-dialog-styles';
        st.textContent = [
            '.asic-modal-dialog-backdrop{position:fixed;inset:0;z-index:99999;background:rgba(15,10,30,0.58);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;padding:20px;opacity:0;transition:opacity .2s ease;}',
            '.asic-modal-dialog-backdrop.is-open{opacity:1;}',
            '.asic-modal-dialog-box{width:100%;max-width:430px;background:#fff;border-radius:20px;padding:28px 26px 24px;box-shadow:0 24px 60px rgba(15,23,42,.28),0 0 0 1px rgba(148,163,184,.16);text-align:center;transform:scale(.92) translateY(10px);transition:transform .22s cubic-bezier(.22,1,.36,1);font-family:"Poppins",system-ui,-apple-system,sans-serif;}',
            '.asic-modal-dialog-backdrop.is-open .asic-modal-dialog-box{transform:scale(1) translateY(0);}',
            '.asic-modal-dialog-icon{width:62px;height:62px;border-radius:50%;margin:0 auto 16px;display:flex;align-items:center;justify-content:center;font-size:1.65rem;}',
            '.asic-modal-dialog-icon.is-danger{background:#fef2f2;color:#ef4444;box-shadow:0 0 0 6px rgba(239,68,68,.08);}',
            '.asic-modal-dialog-icon.is-warning{background:#fffbeb;color:#f59e0b;box-shadow:0 0 0 6px rgba(245,158,11,.08);}',
            '.asic-modal-dialog-icon.is-success{background:#ecfdf5;color:#10b981;box-shadow:0 0 0 6px rgba(16,185,129,.08);}',
            '.asic-modal-dialog-icon.is-info{background:#f5f3ff;color:#7c3aed;box-shadow:0 0 0 6px rgba(124,58,237,.08);}',
            '.asic-modal-dialog-title{font-size:1.15rem;font-weight:700;color:#1e293b;margin:0 0 8px;}',
            '.asic-modal-dialog-text{font-size:.94rem;color:#475569;line-height:1.55;margin:0 0 22px;white-space:pre-line;word-break:break-word;}',
            '.asic-modal-dialog-input{width:100%;padding:11px 14px;border-radius:12px;border:1.5px solid #cbd5e1;font-size:.94rem;color:#1e293b;background:#f8fafc;margin-bottom:20px;outline:none;',
            'transition:border-color .15s ease,box-shadow .15s ease;}',
            '.asic-modal-dialog-input:focus{border-color:#7c3aed;background:#fff;box-shadow:0 0 0 3px rgba(124,58,237,.15);}',
            '.asic-modal-dialog-actions{display:flex;gap:10px;justify-content:center;}',
            '.asic-modal-dialog-btn{flex:1;min-height:44px;padding:10px 18px;border-radius:12px;font-size:.92rem;font-weight:600;border:none;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:8px;transition:transform .12s ease,filter .15s ease,background .15s ease;}',
            '.asic-modal-dialog-btn:active{transform:scale(.97);}',
            '.asic-modal-dialog-btn.btn-cancel{background:#f1f5f9;color:#475569;}',
            '.asic-modal-dialog-btn.btn-cancel:hover{background:#e2e8f0;color:#1e293b;}',
            '.asic-modal-dialog-btn.btn-confirm-danger{background:linear-gradient(135deg,#ef4444,#dc2626);color:#fff;box-shadow:0 6px 16px rgba(239,68,68,.28);}',
            '.asic-modal-dialog-btn.btn-confirm-primary{background:linear-gradient(135deg,#7c3aed,#5b21b6);color:#fff;box-shadow:0 6px 16px rgba(124,58,237,.28);}',
            'html[data-oscuro="1"] .asic-modal-dialog-box{background:#1e1b2e;box-shadow:0 24px 60px rgba(0,0,0,.65),0 0 0 1px rgba(255,255,255,.1);}',
            'html[data-oscuro="1"] .asic-modal-dialog-title{color:#f8fafc;}',
            'html[data-oscuro="1"] .asic-modal-dialog-text{color:#cbd5e1;}',
            'html[data-oscuro="1"] .asic-modal-dialog-input{background:rgba(15,23,42,.6);border-color:rgba(255,255,255,.16);color:#f8fafc;}',
            'html[data-oscuro="1"] .asic-modal-dialog-btn.btn-cancel{background:rgba(255,255,255,.08);color:#cbd5e1;}'
        ].join('');
        document.head.appendChild(st);
    }

    function escaparHtml(str) {
        return String(str == null ? '' : str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    function detectarPeligro(texto) {
        return /(eliminar|borrar|vaciar|restaurar|quitar|permanentemente|deshacer|reemplazar|papelera)/i.test(String(texto || ''));
    }

    window.asicConfirm = function (mensaje, opciones) {
        asegurarEstilosModal();
        var opts = opciones || {};
        var textoLimpio = String(mensaje || '¿Está seguro de realizar esta acción?').replace(/^⚠️\s*/i, '').trim();
        var esPeligro = opts.peligro !== undefined ? !!opts.peligro : detectarPeligro(textoLimpio);
        var titulo = opts.titulo || (esPeligro ? 'Confirmar acción' : 'Confirmación');
        var textoConfirmar = opts.textoConfirmar || (esPeligro ? 'Sí, confirmar' : 'Continuar');
        var textoCancelar = opts.textoCancelar || 'Cancelar';
        var iconoClase = opts.icono || (esPeligro ? 'fas fa-trash-alt' : 'fas fa-question');
        var colorIcono = esPeligro ? 'is-danger' : 'is-info';
        var claseBtn = esPeligro ? 'btn-confirm-danger' : 'btn-confirm-primary';

        return new Promise(function (resolve) {
            var backdrop = document.createElement('div');
            backdrop.className = 'asic-modal-dialog-backdrop';
            backdrop.innerHTML =
                '<div class="asic-modal-dialog-box" role="dialog" aria-modal="true">' +
                    '<div class="asic-modal-dialog-icon ' + colorIcono + '">' +
                        '<i class="' + iconoClase + '"></i>' +
                    '</div>' +
                    '<h4 class="asic-modal-dialog-title">' + escaparHtml(titulo) + '</h4>' +
                    '<p class="asic-modal-dialog-text">' + escaparHtml(textoLimpio) + '</p>' +
                    '<div class="asic-modal-dialog-actions">' +
                        '<button type="button" class="asic-modal-dialog-btn btn-cancel" data-role="cancel">' +
                            escaparHtml(textoCancelar) +
                        '</button>' +
                        '<button type="button" class="asic-modal-dialog-btn ' + claseBtn + '" data-role="confirm">' +
                            '<i class="fas fa-check"></i> ' + escaparHtml(textoConfirmar) +
                        '</button>' +
                    '</div>' +
                '</div>';

            document.body.appendChild(backdrop);
            requestAnimationFrame(function () {
                backdrop.classList.add('is-open');
            });

            var btnConfirm = backdrop.querySelector('[data-role="confirm"]');
            var btnCancel = backdrop.querySelector('[data-role="cancel"]');
            if (btnConfirm) btnConfirm.focus();

            var resuelto = false;
            function cerrar(resultado) {
                if (resuelto) return;
                resuelto = true;
                document.removeEventListener('keydown', alPresionarTecla, true);
                backdrop.classList.remove('is-open');
                setTimeout(function () {
                    if (backdrop.parentNode) backdrop.parentNode.removeChild(backdrop);
                }, 200);
                resolve(resultado);
            }

            function alPresionarTecla(ev) {
                if (ev.key === 'Escape') {
                    ev.preventDefault();
                    cerrar(false);
                } else if (ev.key === 'Enter') {
                    ev.preventDefault();
                    cerrar(true);
                }
            }

            document.addEventListener('keydown', alPresionarTecla, true);
            btnCancel.addEventListener('click', function () { cerrar(false); });
            btnConfirm.addEventListener('click', function () { cerrar(true); });
            backdrop.addEventListener('click', function (ev) {
                if (ev.target === backdrop) cerrar(false);
            });
        });
    };

    window.asicAlert = function (mensaje, opciones) {
        asegurarEstilosModal();
        var opts = opciones || {};
        var texto = String(mensaje == null ? '' : mensaje).trim();
        var tipo = opts.tipo;
        if (!tipo) {
            if (/(error|fallo|falló|inválid|no se pudo|bloquead|❌)/i.test(texto)) tipo = 'danger';
            else if (/(atención|advertencia|faltan|seleccione|requerid|⚠️)/i.test(texto)) tipo = 'warning';
            else if (/(éxito|correctamente|completad|guardad|✅)/i.test(texto)) tipo = 'success';
            else tipo = 'info';
        }
        var textoLimpio = texto.replace(/^(❌|⚠️|✅)\s*/g, '');
        var mapaTitulo = {
            danger: 'Atención',
            warning: 'Aviso del Sistema',
            success: 'Operación Exitosa',
            info: 'Información'
        };
        var mapaIcono = {
            danger: 'fas fa-exclamation-triangle',
            warning: 'fas fa-exclamation-circle',
            success: 'fas fa-check-circle',
            info: 'fas fa-info-circle'
        };

        var titulo = opts.titulo || mapaTitulo[tipo] || 'Aviso';
        var icono = opts.icono || mapaIcono[tipo] || 'fas fa-info-circle';
        var claseBtn = tipo === 'danger' ? 'btn-confirm-danger' : 'btn-confirm-primary';

        return new Promise(function (resolve) {
            var backdrop = document.createElement('div');
            backdrop.className = 'asic-modal-dialog-backdrop';
            backdrop.innerHTML =
                '<div class="asic-modal-dialog-box" role="alertdialog" aria-modal="true">' +
                    '<div class="asic-modal-dialog-icon is-' + tipo + '">' +
                        '<i class="' + icono + '"></i>' +
                    '</div>' +
                    '<h4 class="asic-modal-dialog-title">' + escaparHtml(titulo) + '</h4>' +
                    '<p class="asic-modal-dialog-text">' + escaparHtml(textoLimpio) + '</p>' +
                    '<div class="asic-modal-dialog-actions">' +
                        '<button type="button" class="asic-modal-dialog-btn ' + claseBtn + '" data-role="ok">' +
                            'Entendido' +
                        '</button>' +
                    '</div>' +
                '</div>';

            document.body.appendChild(backdrop);
            requestAnimationFrame(function () {
                backdrop.classList.add('is-open');
            });

            var btnOk = backdrop.querySelector('[data-role="ok"]');
            if (btnOk) btnOk.focus();

            var resuelto = false;
            function cerrar() {
                if (resuelto) return;
                resuelto = true;
                document.removeEventListener('keydown', alPresionarTecla, true);
                backdrop.classList.remove('is-open');
                setTimeout(function () {
                    if (backdrop.parentNode) backdrop.parentNode.removeChild(backdrop);
                }, 200);
                resolve();
            }

            function alPresionarTecla(ev) {
                if (ev.key === 'Escape' || ev.key === 'Enter') {
                    ev.preventDefault();
                    cerrar();
                }
            }

            document.addEventListener('keydown', alPresionarTecla, true);
            btnOk.addEventListener('click', cerrar);
            backdrop.addEventListener('click', function (ev) {
                if (ev.target === backdrop) cerrar();
            });
        });
    };

    window.asicPrompt = function (mensaje, valorInicial, opciones) {
        asegurarEstilosModal();
        var opts = opciones || {};
        var titulo = opts.titulo || 'Ingresar información';
        return new Promise(function (resolve) {
            var backdrop = document.createElement('div');
            backdrop.className = 'asic-modal-dialog-backdrop';
            backdrop.innerHTML =
                '<div class="asic-modal-dialog-box" role="dialog" aria-modal="true">' +
                    '<div class="asic-modal-dialog-icon is-info">' +
                        '<i class="fas fa-pen"></i>' +
                    '</div>' +
                    '<h4 class="asic-modal-dialog-title">' + escaparHtml(titulo) + '</h4>' +
                    '<p class="asic-modal-dialog-text">' + escaparHtml(mensaje || '') + '</p>' +
                    '<input type="text" class="asic-modal-dialog-input" value="' + escaparHtml(valorInicial || '') + '" />' +
                    '<div class="asic-modal-dialog-actions">' +
                        '<button type="button" class="asic-modal-dialog-btn btn-cancel" data-role="cancel">Cancelar</button>' +
                        '<button type="button" class="asic-modal-dialog-btn btn-confirm-primary" data-role="confirm">' +
                            '<i class="fas fa-check"></i> Guardar' +
                        '</button>' +
                    '</div>' +
                '</div>';

            document.body.appendChild(backdrop);
            requestAnimationFrame(function () {
                backdrop.classList.add('is-open');
            });

            var input = backdrop.querySelector('.asic-modal-dialog-input');
            var btnConfirm = backdrop.querySelector('[data-role="confirm"]');
            var btnCancel = backdrop.querySelector('[data-role="cancel"]');
            if (input) {
                input.focus();
                input.select();
            }

            var resuelto = false;
            function cerrar(valor) {
                if (resuelto) return;
                resuelto = true;
                document.removeEventListener('keydown', alPresionarTecla, true);
                backdrop.classList.remove('is-open');
                setTimeout(function () {
                    if (backdrop.parentNode) backdrop.parentNode.removeChild(backdrop);
                }, 200);
                resolve(valor);
            }

            function alPresionarTecla(ev) {
                if (ev.key === 'Escape') {
                    ev.preventDefault();
                    cerrar(null);
                } else if (ev.key === 'Enter') {
                    ev.preventDefault();
                    cerrar(input ? input.value : '');
                }
            }

            document.addEventListener('keydown', alPresionarTecla, true);
            btnCancel.addEventListener('click', function () { cerrar(null); });
            btnConfirm.addEventListener('click', function () { cerrar(input ? input.value : ''); });
            backdrop.addEventListener('click', function (ev) {
                if (ev.target === backdrop) cerrar(null);
            });
        });
    };

    window.alert = function (mensaje) {
        return window.asicAlert(mensaje);
    };

    window.enviarPost = function (url) {
        var form = document.createElement('form');
        form.method = 'post';
        form.action = url;
        form.className = 'no-dirty-check';
        var token = document.createElement('input');
        token.type = 'hidden';
        token.name = 'csrfmiddlewaretoken';
        token.value = window.CSRF_TOKEN || (document.querySelector('meta[name="csrf-token"]') && document.querySelector('meta[name="csrf-token"]').content) || '';
        form.appendChild(token);
        document.body.appendChild(form);
        form.submit();
    };

    document.addEventListener('click', function (e) {
        var triggerConfirm = e.target.closest ? e.target.closest('[data-confirm]:not(form)') : null;
        if (triggerConfirm) {
            if (triggerConfirm.dataset.asicConfirmed === '1') {
                triggerConfirm.dataset.asicConfirmed = '';
                return;
            }
            e.preventDefault();
            e.stopPropagation();
            var msg = triggerConfirm.getAttribute('data-confirm');
            window.asicConfirm(msg).then(function (ok) {
                if (!ok) return;
                if (triggerConfirm.matches('a[data-post]')) {
                    window.enviarPost(triggerConfirm.href);
                } else if (triggerConfirm.matches('a[href]')) {
                    window.location.href = triggerConfirm.href;
                } else if (triggerConfirm.matches('button[type="submit"], input[type="submit"]')) {
                    var targetFormId = triggerConfirm.getAttribute('form');
                    var form = targetFormId ? document.getElementById(targetFormId) : triggerConfirm.closest('form');
                    if (form) {
                        form.dataset.asicConfirmed = '1';
                        form.classList.add('no-dirty-check');
                        form.submit();
                    }
                } else {
                    triggerConfirm.dataset.asicConfirmed = '1';
                    triggerConfirm.click();
                }
            });
            return;
        }

        var enlace = e.target.closest ? e.target.closest('a[data-post]') : null;
        if (!enlace || e.defaultPrevented) return;
        e.preventDefault();
        window.enviarPost(enlace.href);
    }, true);

    document.addEventListener('submit', function (e) {
        var form = e.target;
        if (!form || !form.hasAttribute || !form.hasAttribute('data-confirm')) return;
        if (form.dataset.asicConfirmed === '1') {
            form.dataset.asicConfirmed = '';
            return;
        }
        e.preventDefault();
        e.stopPropagation();
        var msg = form.getAttribute('data-confirm');
        window.asicConfirm(msg).then(function (ok) {
            if (!ok) return;
            form.dataset.asicConfirmed = '1';
            form.classList.add('no-dirty-check');
            form.submit();
        });
    }, true);
})();

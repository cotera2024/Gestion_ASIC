(function () {
    var NUMERICOS = /(^|_|-)(cedula|telefono|numero_cuenta|rif_numero)($|_|-)/i;

    function ajustar(campo) {
        if (!campo.name || campo.inputMode) return;
        if (campo.type === 'email') {
            campo.setAttribute('autocapitalize', 'none');
            campo.setAttribute('autocorrect', 'off');
        } else if (campo.type === 'text' && NUMERICOS.test(campo.name)) {
            campo.inputMode = 'numeric';
        } else if (campo.type === 'text' && campo.classList.contains('input-numeric')) {
            campo.inputMode = 'numeric';
        }
    }

    function revisar(raiz) {
        if (raiz.querySelectorAll) raiz.querySelectorAll('input').forEach(ajustar);
    }

    var MAPA_TITULOS = {
        'modulo': 'Filtrar por Sección',
        'severidad': 'Nivel de Severidad',
        'rango': 'Rango de Fechas',
        'planilla': 'Seleccionar Planilla',
        'destino': 'Destino del Respaldo',
        'frecuencia': 'Frecuencia Automática',
        'categoria': 'Carpeta de Destino',
        'tipo-unidad': 'Tipo de Magnitud',
        'unidad-origen': 'Unidad de Origen',
        'unidad-destino': 'Unidad de Destino',
        'codigo_telefono': 'Código de Operadora',
        'id_cargo': 'Seleccionar Cargo',
        'cargo': 'Seleccionar Cargo',
        'id_funciones': 'Seleccionar Función',
        'funciones': 'Seleccionar Función',
        'id_grado_instruccion': 'Grado de Instrucción',
        'grado_instruccion': 'Grado de Instrucción',
        'id_sexo': 'Sexo',
        'sexo': 'Sexo',
        'id_estatus': 'Estatus Laboral',
        'estatus': 'Estatus Laboral',
        'id_dependencia': 'Dependencia',
        'dependencia': 'Dependencia',
        'id_tipo_personal': 'Tipo de Personal',
        'tipo_personal': 'Tipo de Personal'
    };

    function iconoSegunSelect(selectEl) {
        var clave = ((selectEl.id || '') + ' ' + (selectEl.name || '')).toLowerCase();
        if (clave.indexOf('cargo') !== -1) return 'fa-user-tie';
        if (clave.indexOf('grado') !== -1) return 'fa-graduation-cap';
        if (clave.indexOf('funcion') !== -1) return 'fa-tasks';
        if (clave.indexOf('telefono') !== -1 || selectEl.classList.contains('phone-prefix')) return 'fa-phone-alt';
        if (clave.indexOf('dependencia') !== -1) return 'fa-building';
        if (clave.indexOf('estatus') !== -1) return 'fa-user-check';
        if (clave.indexOf('sexo') !== -1) return 'fa-venus-mars';
        if (clave.indexOf('severidad') !== -1 || clave.indexOf('modulo') !== -1) return 'fa-shield-alt';
        if (clave.indexOf('rango') !== -1 || clave.indexOf('frecuencia') !== -1) return 'fa-calendar-alt';
        if (clave.indexOf('destino') !== -1) return 'fa-cloud-upload-alt';
        if (clave.indexOf('categoria') !== -1) return 'fa-folder-open';
        if (clave.indexOf('planilla') !== -1) return 'fa-file-signature';
        if (clave.indexOf('unidad') !== -1) return 'fa-balance-scale';
        return 'fa-list-ul';
    }

    function obtenerTituloSelect(selectEl) {
        var attrLabel = selectEl.getAttribute('data-label') || selectEl.getAttribute('aria-label') || selectEl.getAttribute('title');
        if (attrLabel && attrLabel.trim()) {
            return attrLabel.replace(/[*:]$/g, '').trim();
        }
        if (selectEl.id) {
            var lblFor = document.querySelector('label[for="' + selectEl.id + '"]');
            if (lblFor && lblFor.textContent.trim()) {
                return lblFor.textContent.replace(/\*/g, '').replace(/:$/g, '').trim();
            }
        }
        var iosRow = selectEl.closest('.ios-row');
        if (iosRow) {
            var span = iosRow.querySelector('span');
            if (span && span.textContent.trim()) return span.textContent.trim();
        }
        var contenedor = selectEl.closest('.form-group, .mb-3, .mb-2, .col-6, .col-12, .col-5, .col-7, .exp-field, .p-3');
        if (contenedor) {
            var lbl = contenedor.querySelector('label');
            if (lbl && lbl.textContent.trim()) {
                return lbl.textContent.replace(/\*/g, '').replace(/:$/g, '').trim();
            }
        }
        var key = selectEl.name || selectEl.id || '';
        if (MAPA_TITULOS[key]) return MAPA_TITULOS[key];
        return 'Seleccionar opción';
    }

    function esSelectInterceptable(el) {
        if (!el || el.tagName !== 'SELECT') return false;
        if (el.multiple || el.disabled) return false;
        if (el.classList.contains('d-none') || el.hasAttribute('data-native-select')) return false;
        if (el.offsetParent === null && getComputedStyle(el).display === 'none') return false;

        if (window.jQuery && window.jQuery(el).data('asic-native-ready')) return false;
        return true;
    }

    var ultimoOpenTs = 0;

    function cerrarSelectorUniversal(backdrop) {
        if (!backdrop) backdrop = document.querySelector('.asic-uni-select-backdrop');
        if (!backdrop) return;
        backdrop.classList.remove('is-open');
        setTimeout(function () {
            if (backdrop.parentNode) backdrop.parentNode.removeChild(backdrop);
        }, 220);
    }

    function abrirSelectorMovilUniversal(selectEl) {
        if (!esSelectInterceptable(selectEl)) return;
        var ahora = Date.now();
        if (ahora - ultimoOpenTs < 220) return;
        ultimoOpenTs = ahora;

        try { selectEl.blur(); } catch (e) {}

        var existente = document.querySelector('.asic-uni-select-backdrop');
        if (existente && existente.parentNode) existente.parentNode.removeChild(existente);

        var titulo = obtenerTituloSelect(selectEl);
        var icono = iconoSegunSelect(selectEl);
        var opcionesRaw = Array.from(selectEl.options || []);
        var valorActual = selectEl.value;

        var opcionesValidas = opcionesRaw.filter(function (opt) {
            var txt = (opt.text || '').trim();
            if (opt.value === '' && (/^[-—\s]+$/.test(txt) || /^--\s*seleccion/i.test(txt))) {
                return false;
            }
            return txt.length > 0;
        });

        if (opcionesValidas.length === 0) opcionesValidas = opcionesRaw;

        var mostrarBuscador = opcionesValidas.length > 5;

        var backdrop = document.createElement('div');
        backdrop.className = 'asic-uni-select-backdrop';
        backdrop.setAttribute('role', 'dialog');
        backdrop.setAttribute('aria-modal', 'true');

        var sheet = document.createElement('div');
        sheet.className = 'asic-uni-select-sheet';

        var htmlHeader =
            '<div class="asic-uni-sheet-pill"></div>' +
            '<div class="asic-uni-sheet-header">' +
                '<div class="asic-uni-sheet-title-wrap">' +
                    '<div class="asic-uni-sheet-icon"><i class="fas ' + icono + '"></i></div>' +
                    '<h3 class="asic-uni-sheet-title"></h3>' +
                '</div>' +
                '<button type="button" class="asic-uni-sheet-close" aria-label="Cerrar"><i class="fas fa-times"></i></button>' +
            '</div>';

        if (mostrarBuscador) {
            htmlHeader +=
                '<div class="asic-uni-search-wrap">' +
                    '<i class="fas fa-search asic-uni-search-icon"></i>' +
                    '<input type="search" class="asic-uni-search-input" placeholder="Buscar opción..." autocomplete="off">' +
                '</div>';
        }

        htmlHeader += '<div class="asic-uni-sheet-list"></div>';
        sheet.innerHTML = htmlHeader;
        sheet.querySelector('.asic-uni-sheet-title').textContent = titulo;

        var listEl = sheet.querySelector('.asic-uni-sheet-list');
        var btnSeleccionado = null;

        opcionesValidas.forEach(function (opt) {
            var btn = document.createElement('button');
            btn.type = 'button';
            var esActual = String(opt.value) === String(valorActual);
            btn.className = 'asic-uni-opt-btn' + (esActual ? ' is-selected' : '') + (opt.disabled ? ' is-disabled' : '');
            var labelTxt = (opt.text || '').replace(/^---+\s*|\s*---+$/g, '').trim();
            btn.setAttribute('data-search', labelTxt.toLowerCase());

            btn.innerHTML =
                '<span class="asic-uni-opt-left">' +
                    '<span class="asic-uni-opt-bullet"><i class="fas ' + (opt.disabled ? 'fa-lock' : icono) + '"></i></span>' +
                    '<span class="asic-uni-opt-label"></span>' +
                '</span>' +
                '<span class="asic-uni-opt-check"><i class="fas fa-check"></i></span>';

            btn.querySelector('.asic-uni-opt-label').textContent = labelTxt;

            if (!opt.disabled) {
                btn.addEventListener('click', function (ev) {
                    ev.preventDefault();
                    ev.stopPropagation();

                    listEl.querySelectorAll('.asic-uni-opt-btn').forEach(function (b) {
                        b.classList.remove('is-selected');
                    });
                    btn.classList.add('is-selected');

                    var cambio = String(selectEl.value) !== String(opt.value);
                    selectEl.value = opt.value;
                    opt.selected = true;

                    if (cambio) {
                        selectEl.dispatchEvent(new Event('input', { bubbles: true }));
                        selectEl.dispatchEvent(new Event('change', { bubbles: true }));
                    }

                    setTimeout(function () {
                        cerrarSelectorUniversal(backdrop);
                    }, 90);
                });
            }

            if (esActual) btnSeleccionado = btn;
            listEl.appendChild(btn);
        });

        var searchInput = sheet.querySelector('.asic-uni-search-input');
        if (searchInput) {
            searchInput.addEventListener('input', function () {
                var q = (searchInput.value || '').toLowerCase().trim();
                var visibles = 0;
                listEl.querySelectorAll('.asic-uni-opt-btn').forEach(function (b) {
                    var txt = b.getAttribute('data-search') || '';
                    if (!q || txt.indexOf(q) !== -1) {
                        b.style.display = '';
                        visibles++;
                    } else {
                        b.style.display = 'none';
                    }
                });
                var msgVacio = listEl.querySelector('.asic-uni-empty');
                if (visibles === 0) {
                    if (!msgVacio) {
                        msgVacio = document.createElement('div');
                        msgVacio.className = 'asic-uni-empty text-center py-3 text-muted small';
                        msgVacio.textContent = 'Sin coincidencias para tu búsqueda';
                        listEl.appendChild(msgVacio);
                    }
                } else if (msgVacio) {
                    msgVacio.remove();
                }
            });
        }

        sheet.querySelector('.asic-uni-sheet-close').addEventListener('click', function () {
            cerrarSelectorUniversal(backdrop);
        });

        backdrop.addEventListener('click', function (ev) {
            if (ev.target === backdrop) {
                cerrarSelectorUniversal(backdrop);
            }
        });

        backdrop.appendChild(sheet);
        document.body.appendChild(backdrop);

        requestAnimationFrame(function () {
            backdrop.classList.add('is-open');
            if (btnSeleccionado && btnSeleccionado.scrollIntoView) {
                btnSeleccionado.scrollIntoView({ block: 'nearest' });
            }
        });
    }

    function instalarInterceptorSelects() {
        var touchStartPos = null;
        var touchMoved = false;

        document.addEventListener('touchstart', function (e) {
            var selectEl = e.target && e.target.closest ? e.target.closest('select') : null;
            if (!esSelectInterceptable(selectEl)) {
                touchStartPos = null;
                return;
            }
            var t = e.touches && e.touches[0];
            if (t) {
                touchStartPos = { x: t.clientX, y: t.clientY, el: selectEl };
                touchMoved = false;
            }
        }, { passive: true, capture: true });

        document.addEventListener('touchmove', function (e) {
            if (!touchStartPos) return;
            var t = e.touches && e.touches[0];
            if (t && (Math.abs(t.clientX - touchStartPos.x) > 10 || Math.abs(t.clientY - touchStartPos.y) > 10)) {
                touchMoved = true;
            }
        }, { passive: true, capture: true });

        document.addEventListener('touchend', function (e) {
            if (!touchStartPos) return;
            var info = touchStartPos;
            touchStartPos = null;
            if (!touchMoved && esSelectInterceptable(info.el)) {
                if (e.cancelable) e.preventDefault();
                e.stopPropagation();
                abrirSelectorMovilUniversal(info.el);
            }
        }, { passive: false, capture: true });

        document.addEventListener('mousedown', function (e) {
            var selectEl = e.target && e.target.closest ? e.target.closest('select') : null;
            if (esSelectInterceptable(selectEl)) {
                e.preventDefault();
                e.stopPropagation();
                abrirSelectorMovilUniversal(selectEl);
            }
        }, true);

        document.addEventListener('click', function (e) {
            var selectEl = e.target && e.target.closest ? e.target.closest('select') : null;
            if (esSelectInterceptable(selectEl)) {
                e.preventDefault();
                e.stopPropagation();
                abrirSelectorMovilUniversal(selectEl);
            }
        }, true);

        document.addEventListener('keydown', function (e) {
            var selectEl = e.target && e.target.closest ? e.target.closest('select') : null;
            if (esSelectInterceptable(selectEl) && (e.key === ' ' || e.key === 'Enter' || e.key === 'ArrowDown')) {
                e.preventDefault();
                e.stopPropagation();
                abrirSelectorMovilUniversal(selectEl);
            }
        }, true);
    }

    window.ASIC_MobileSelect = {
        open: abrirSelectorMovilUniversal,
        close: cerrarSelectorUniversal
    };

    if (!window._asicDialogInitialized) {
        window._asicDialogInitialized = true;

        function escaparHtml(str) {
            return String(str == null ? '' : str)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;');
        }

        function detectarPeligro(texto) {
            return /(eliminar|borrar|vaciar|restaurar|quitar|permanentemente|deshacer|reemplazar|sobrescrib|papelera)/i.test(String(texto || ''));
        }

        window.asicConfirm = function (mensaje, opciones) {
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
                var resuelto = false;
                function cerrar(resultado) {
                    if (resuelto) return;
                    resuelto = true;
                    backdrop.classList.remove('is-open');
                    setTimeout(function () {
                        if (backdrop.parentNode) backdrop.parentNode.removeChild(backdrop);
                    }, 200);
                    resolve(resultado);
                }

                btnCancel.addEventListener('click', function () { cerrar(false); });
                btnConfirm.addEventListener('click', function () { cerrar(true); });
                backdrop.addEventListener('click', function (ev) {
                    if (ev.target === backdrop) cerrar(false);
                });
            });
        };

        window.asicAlert = function (mensaje, opciones) {
            var opts = opciones || {};
            var texto = String(mensaje == null ? '' : mensaje).trim();
            var tipo = opts.tipo;
            if (!tipo) {
                if (/(error|fallo|falló|inválid|no se pudo|bloquead|❌)/i.test(texto)) tipo = 'danger';
                else if (/(atención|advertencia|faltan|seleccione|requerid|corrige|⚠️)/i.test(texto)) tipo = 'warning';
                else if (/(éxito|exitos|correctamente|completad|guardad|copiad|✅)/i.test(texto)) tipo = 'success';
                else tipo = 'info';
            }
            var textoLimpio = texto.replace(/^(❌|⚠️|✅)\s*/g, '');
            var mapaTitulo = { danger: 'Atención', warning: 'Aviso del Sistema', success: 'Operación Exitosa', info: 'Información' };
            var mapaIcono = { danger: 'fas fa-exclamation-triangle', warning: 'fas fa-exclamation-circle', success: 'fas fa-check-circle', info: 'fas fa-info-circle' };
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
                            '<button type="button" class="asic-modal-dialog-btn ' + claseBtn + '" data-role="ok">Entendido</button>' +
                        '</div>' +
                    '</div>';

                document.body.appendChild(backdrop);
                requestAnimationFrame(function () {
                    backdrop.classList.add('is-open');
                });

                var btnOk = backdrop.querySelector('[data-role="ok"]');
                var resuelto = false;
                function cerrar() {
                    if (resuelto) return;
                    resuelto = true;
                    backdrop.classList.remove('is-open');
                    setTimeout(function () {
                        if (backdrop.parentNode) backdrop.parentNode.removeChild(backdrop);
                    }, 200);
                    resolve();
                }

                btnOk.addEventListener('click', cerrar);
                backdrop.addEventListener('click', function (ev) {
                    if (ev.target === backdrop) cerrar();
                });
            });
        };

        window.asicPrompt = function (mensaje, valorInicial, opciones) {
            var opts = opciones || {};
            var titulo = opts.titulo || 'Ingresar información';
            return new Promise(function (resolve) {
                var backdrop = document.createElement('div');
                backdrop.className = 'asic-modal-dialog-backdrop';
                backdrop.innerHTML =
                    '<div class="asic-modal-dialog-box" role="dialog" aria-modal="true">' +
                        '<div class="asic-modal-dialog-icon is-info"><i class="fas fa-pen"></i></div>' +
                        '<h4 class="asic-modal-dialog-title">' + escaparHtml(titulo) + '</h4>' +
                        '<p class="asic-modal-dialog-text">' + escaparHtml(mensaje || '') + '</p>' +
                        '<input type="text" class="asic-modal-dialog-input" value="' + escaparHtml(valorInicial || '') + '" />' +
                        '<div class="asic-modal-dialog-actions">' +
                            '<button type="button" class="asic-modal-dialog-btn btn-cancel" data-role="cancel">Cancelar</button>' +
                            '<button type="button" class="asic-modal-dialog-btn btn-confirm-primary" data-role="confirm"><i class="fas fa-check"></i> Guardar</button>' +
                        '</div>' +
                    '</div>';

                document.body.appendChild(backdrop);
                requestAnimationFrame(function () { backdrop.classList.add('is-open'); });

                var input = backdrop.querySelector('.asic-modal-dialog-input');
                var btnConfirm = backdrop.querySelector('[data-role="confirm"]');
                var btnCancel = backdrop.querySelector('[data-role="cancel"]');
                if (input) { input.focus(); input.select(); }

                var resuelto = false;
                function cerrar(valor) {
                    if (resuelto) return;
                    resuelto = true;
                    backdrop.classList.remove('is-open');
                    setTimeout(function () {
                        if (backdrop.parentNode) backdrop.parentNode.removeChild(backdrop);
                    }, 200);
                    resolve(valor);
                }

                btnCancel.addEventListener('click', function () { cerrar(null); });
                btnConfirm.addEventListener('click', function () { cerrar(input ? input.value : ''); });
                backdrop.addEventListener('click', function (ev) { if (ev.target === backdrop) cerrar(null); });
            });
        };

        window.alert = function (mensaje) {
            return window.asicAlert(mensaje);
        };

        if (!window.enviarPost) {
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
        }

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
    }

    function instalarControlPullToRefresh() {
        function estaEnElTopeAbsoluto() {
            if (window.scrollY > 0 || (document.documentElement && document.documentElement.scrollTop > 0) || (document.body && document.body.scrollTop > 0)) {
                return false;
            }
            var scrollables = document.querySelectorAll('.dataTables_scrollBody, .table-responsive, .modal.show, [style*="overflow-y: auto"], [style*="overflow-y: scroll"], [class*="scroll"]');
            for (var i = 0; i < scrollables.length; i++) {
                if (scrollables[i].scrollTop > 0) {
                    return false;
                }
            }
            return true;
        }

        function notificarScrollNativo() {
            if (window.ASICNativo && typeof window.ASICNativo.habilitarRecarga === 'function') {
                window.ASICNativo.habilitarRecarga(estaEnElTopeAbsoluto());
            }
        }

        window.addEventListener('scroll', notificarScrollNativo, { passive: true });
        document.addEventListener('scroll', notificarScrollNativo, { passive: true, capture: true });
        document.addEventListener('touchstart', notificarScrollNativo, { passive: true });
        document.addEventListener('touchmove', notificarScrollNativo, { passive: true });
        document.addEventListener('touchend', notificarScrollNativo, { passive: true });
    }

    function iniciar() {
        revisar(document);
        instalarInterceptorSelects();
        instalarControlPullToRefresh();
        new MutationObserver(function (cambios) {
            cambios.forEach(function (c) { c.addedNodes.forEach(revisar); });
        }).observe(document.body, { childList: true, subtree: true });
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
    else iniciar();
})();

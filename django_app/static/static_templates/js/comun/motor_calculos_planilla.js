(function (window, $) {
    'use strict';

    let _catalogosCache = null;
    let _catalogosPromise = null;

    function esc(v) {
        if (typeof window.escaparHtml === 'function') return window.escaparHtml(v);
        if (v === null || v === undefined) return '';
        return String(v)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function esActivo(v) {
        return v === true || v === 'true' || v === 'True' || v === 1 || v === '1' || v === 'on';
    }

    function fechaHoyISO() {
        const d = new Date();
        const y = d.getFullYear();
        const m = String(d.getMonth() + 1).padStart(2, '0');
        const day = String(d.getDate()).padStart(2, '0');
        return `${y}-${m}-${day}`;
    }

    function parsearFechaISO(str) {
        const s = String(str || '').trim();
        const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
        if (!m) return null;
        const dt = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
        if (Number.isNaN(dt.getTime())) return null;
        return dt;
    }

    function obtenerCatalogosASIC() {
        if (_catalogosCache) {
            return $.Deferred().resolve(_catalogosCache).promise();
        }
        if (_catalogosPromise) return _catalogosPromise;
        _catalogosPromise = $.get('/api/planillas/catalogos-asic/')
            .then(function (res) {
                if (res && res.status === 'ok' && res.catalogos) {
                    _catalogosCache = res.catalogos;
                    return _catalogosCache;
                }
                return {};
            })
            .catch(function () {
                _catalogosPromise = null;
                return {};
            });
        return _catalogosPromise;
    }

    function parsearReglasRangos(reglasRaw) {
        const reglas = [];
        String(reglasRaw || '')
            .split('\n')
            .forEach(linea => {
                const idx = linea.indexOf(':');
                if (idx <= 0) return;
                const limite = parseFloat(linea.slice(0, idx).trim());
                const etiqueta = linea.slice(idx + 1).trim();
                if (!Number.isNaN(limite) && etiqueta) {
                    reglas.push({ limite, etiqueta });
                }
            });
        reglas.sort((a, b) => a.limite - b.limite);
        return reglas;
    }

    function clasificarNumero(valor, reglasRaw) {
        if (valor === null || valor === undefined || valor === '') return '';
        const num = parseFloat(valor);
        if (Number.isNaN(num)) return String(valor);
        const reglas = parsearReglasRangos(reglasRaw);
        for (let i = 0; i < reglas.length; i++) {
            if (num <= reglas[i].limite) {
                return reglas[i].etiqueta;
            }
        }
        return String(valor);
    }

    function formatearUnidad(valor, campo) {
        if (valor === null || valor === undefined || valor === '') return '';
        const unidad = campo && campo.unidad_texto ? String(campo.unidad_texto).trim() : '';
        if (!unidad) return String(valor);
        const pos = String(campo.unidad_posicion || 'sufijo').toLowerCase();
        return pos === 'prefijo' ? `${unidad} ${valor}` : `${valor} ${unidad}`;
    }

    function leerValorCampo($form, nombre) {
        if (!nombre) return '';
        const $cb = $form.find(`input[type="checkbox"][name="${nombre}[]"], input[type="checkbox"][name="${nombre}"]`);
        if ($cb.length) {
            return $cb.filter(':checked').map(function () { return $(this).val(); }).get();
        }
        const $rad = $form.find(`input[type="radio"][name="${nombre}"]`);
        if ($rad.length) {
            const $sel = $rad.filter(':checked');
            return $sel.length ? String($sel.val() || '') : '';
        }
        const $el = $form.find(`[name="${nombre}"]`);
        if (!$el.length) return '';
        return $el.val();
    }

    function restaurarValorCampo($form, campo, valor) {
        if (!campo || !campo.name || valor === undefined || valor === null) return;
        const nombre = campo.name;
        if (campo.type === 'checkbox-group') {
            const lista = Array.isArray(valor) ? valor.map(String) : [String(valor)];
            $form.find(`input[type="checkbox"][name="${nombre}[]"], input[type="checkbox"][name="${nombre}"]`).each(function () {
                $(this).prop('checked', lista.includes(String($(this).val())));
            });
            return;
        }
        if (campo.type === 'radio-group') {
            $form.find(`input[type="radio"][name="${nombre}"]`).each(function () {
                $(this).prop('checked', String($(this).val()) === String(valor));
            });
            return;
        }
        const $el = $form.find(`[name="${nombre}"]`);
        if ($el.length) {
            $el.val(valor);
        }
    }

    function evaluarCondicion($form, campo) {
        const condCampo = String(campo.cond_campo || '').trim();
        if (!condCampo) return true;
        const operador = String(campo.cond_operador || 'igual').trim().toLowerCase();
        const esperado = String(campo.cond_valor || '').trim().toLowerCase();
        const origen = leerValorCampo($form, condCampo);

        if (Array.isArray(origen)) {
            const vals = origen.map(x => String(x || '').trim().toLowerCase()).filter(Boolean);
            const tiene = vals.length > 0;
            if (operador === 'no_vacio') return tiene;
            if (operador === 'igual') return vals.includes(esperado);
            if (operador === 'distinto') return tiene && !vals.includes(esperado);
            if (operador === 'contiene') return esperado ? vals.some(x => x.includes(esperado)) : tiene;
            return true;
        }

        const valStr = String(origen || '').trim().toLowerCase();
        if (operador === 'no_vacio') return Boolean(valStr);
        if (operador === 'igual') return valStr === esperado;
        if (operador === 'distinto') return Boolean(valStr) && valStr !== esperado;
        if (operador === 'contiene') return esperado ? valStr.includes(esperado) : Boolean(valStr);
        return true;
    }

    function obtenerContenedorCampo($form, campo, idx) {
        if (campo && campo.name) {
            const $porClase = $form.find(`.field-${campo.name}`).first();
            if ($porClase.length) return $porClase;
            const $inp = $form.find(`[name="${campo.name}"], [name="${campo.name}[]"]`).first();
            if ($inp.length) {
                const $fg = $inp.closest('.form-group');
                if ($fg.length) return $fg;
            }
        }
        return $form.find('.rendered-form').children().eq(idx);
    }

    function iniciarLogicaExcel($form, campos, opciones) {
        if (!$form || !$form.length || !Array.isArray(campos)) return;
        const opts = opciones || {};
        const valoresIniciales = opts.valoresIniciales && typeof opts.valoresIniciales === 'object' ? opts.valoresIniciales : null;
        const esEdicion = Boolean(opts.esEdicion || valoresIniciales);
        const permitirAutoPersonal = opts.permitirAutocompletadoPersonal !== false;

        const RE_CEDULA = /^(?:[VE]-?)?\d{6,9}$/i;
        const RE_TELEFONO = /^(?:\+?58|0)?(?:412|414|416|424|426|2\d{2})\d{7}$/;
        const RE_CORREO = /^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/;
        const hoyISO = fechaHoyISO();

        const mapaVariables = {};
        const mapaTiposVariable = {};
        const destinosTrabajador = {};
        const buscadoresTrabajador = [];
        const selectsCatalogo = [];

        campos.forEach(campo => {
            if (!campo || !campo.name) return;
            const inputName = campo.name;
            const $input = $form.find(`[name="${inputName}"]`);
            const $label = $form.find(`label[for="${inputName}"]`);

            if (campo.excel_id && String(campo.excel_id).trim()) {
                const claveVar = String(campo.excel_id).trim().toLowerCase();
                mapaVariables[claveVar] = inputName;
                mapaTiposVariable[claveVar] = campo.type;
            }

            if (esActivo(campo.help_active) && campo.help_text) {
                if ($label.find('.fa-question-circle').length === 0) {
                    $label.append(
                        ` <i class="fas fa-question-circle text-info ml-1" data-toggle="tooltip" data-placement="right" title="${esc(campo.help_text)}" style="cursor: help;"></i>`
                    );
                }
            }

            if (esActivo(campo.valor_unico)) {
                if ($label.find('.badge-campo-unico').length === 0) {
                    $label.append(' <span class="badge badge-light border text-secondary badge-campo-unico ml-1" title="No permite valores repetidos en esta planilla">Único</span>');
                }
            }

            if (campo.type === 'select' && campo.catalogo_asic && campo.catalogo_asic !== 'manual') {
                selectsCatalogo.push({ $select: $input, clave: String(campo.catalogo_asic).trim().toLowerCase(), name: inputName });
            }

            const esCalculado = campo.type === 'number' && campo.math_accion === 'calcular';
            const varOrigen = campo.type === 'text' && campo.rango_accion === 'clasificador'
                ? String(campo.rango_var_origen || '').trim().toLowerCase()
                : '';

            if (esCalculado || varOrigen) {
                $input.addClass('excel-result-field').prop('readonly', true);
            } else if ($input.length) {
                $input.removeClass('excel-result-field').prop('readonly', false);
            }

            if (campo.type === 'number' && campo.unidad_texto && String(campo.unidad_texto).trim() && $input.length) {
                const unidad = String(campo.unidad_texto).trim();
                const pos = String(campo.unidad_posicion || 'sufijo').toLowerCase();
                if (!$input.parent('.input-group').length) {
                    $input.wrap('<div class="input-group asic-unit-group"></div>');
                    const $addon = $(`<div class="input-group-${pos === 'prefijo' ? 'prepend' : 'append'}"><span class="input-group-text font-weight-bold">${esc(unidad)}</span></div>`);
                    if (pos === 'prefijo') $input.before($addon);
                    else $input.after($addon);
                }
            }

            if (campo.type === 'text' && campo.rango_accion !== 'clasificador') {
                const autoRole = String(campo.trabajador_auto || 'ninguno').trim().toLowerCase();
                let formato = String(campo.formato_texto || 'libre').trim().toLowerCase();
                if (formato === 'libre' && autoRole === 'buscar_cedula') formato = 'cedula';

                if (autoRole === 'buscar_cedula' || autoRole === 'nombre_completo') {
                    if (permitirAutoPersonal) {
                        buscadoresTrabajador.push({ $input: $input, rol: autoRole });
                    }
                    const claveDestino = autoRole === 'buscar_cedula' ? 'cedula' : 'nombre_completo';
                    if (!destinosTrabajador[claveDestino]) destinosTrabajador[claveDestino] = [];
                    destinosTrabajador[claveDestino].push($input);
                } else if (['cargo', 'ubicacion', 'telefono', 'correo'].includes(autoRole)) {
                    if (!destinosTrabajador[autoRole]) destinosTrabajador[autoRole] = [];
                    destinosTrabajador[autoRole].push($input);
                }

                if (autoRole === 'nombre_completo' && permitirAutoPersonal) {
                    $input.attr('autocomplete', 'off');
                    if (!$input.attr('placeholder')) $input.attr('placeholder', 'Escribe nombre o cédula para buscar...');
                } else if (formato === 'cedula') {
                    $input.attr('autocomplete', 'off');
                    if (!$input.attr('placeholder')) $input.attr('placeholder', 'Ej: V-28123456 o 28123456');
                } else if (formato === 'telefono') {
                    $input.attr('inputmode', 'tel');
                    if (!$input.attr('placeholder')) $input.attr('placeholder', 'Ej: 0412-1234567');
                } else if (formato === 'correo') {
                    $input.attr('type', 'email');
                    if (!$input.attr('placeholder')) $input.attr('placeholder', 'Ej: nombre@correo.com');
                }

                if (esActivo(campo.solo_mayusculas)) {
                    $input.css('text-transform', 'uppercase');
                    $input.on('input change', function () {
                        const up = String(this.value || '').toUpperCase();
                        if (this.value !== up) {
                            const start = this.selectionStart;
                            const end = this.selectionEnd;
                            this.value = up;
                            if (typeof this.setSelectionRange === 'function' && start !== null) {
                                try { this.setSelectionRange(start, end); } catch (e) {}
                            }
                        }
                    });
                }

                if (formato !== 'libre') {
                    const validarFormato = function () {
                        const val = String($input.val() || '').trim();
                        let msg = '';
                        if (val) {
                            if (formato === 'cedula' && !RE_CEDULA.test(val.replace(/[\s.]+/g, ''))) {
                                msg = 'Cédula inválida (ej: V-28123456 o 28123456).';
                            } else if (formato === 'telefono' && !RE_TELEFONO.test(val.replace(/[\s\-()]+/g, ''))) {
                                msg = 'Teléfono venezolano inválido (ej: 0412-1234567).';
                            } else if (formato === 'correo' && (val.length > 254 || !RE_CORREO.test(val))) {
                                msg = 'Correo electrónico inválido.';
                            }
                        }
                        if ($input[0] && typeof $input[0].setCustomValidity === 'function') {
                            $input[0].setCustomValidity(msg);
                        }
                        $input.toggleClass('is-invalid', Boolean(msg));
                        const $ancla = $input.closest('.asic-autocomplete-wrap, .asic-unit-group').length
                            ? $input.closest('.asic-autocomplete-wrap, .asic-unit-group')
                            : $input;
                        let $fb = $ancla.siblings('.invalid-feedback-formato');
                        if (msg) {
                            if (!$fb.length) {
                                $fb = $('<small class="text-danger d-block invalid-feedback-formato"></small>');
                                $ancla.after($fb);
                            }
                            $fb.text(msg).show();
                        } else if ($fb.length) {
                            $fb.hide();
                        }
                    };
                    $input.on('blur change', validarFormato);
                    $input.on('input', function () {
                        if ($input.hasClass('is-invalid')) validarFormato();
                    });
                }
            }

            if ((campo.type === 'number' && !esCalculado) || (campo.type === 'text' && campo.rango_accion === 'clasificador' && !varOrigen)) {
                $input.on('input', function () {
                    let limpio = String(this.value || '').replace(/[^0-9.\-]/g, '');
                    limpio = limpio.replace(/(?!^)-/g, '');
                    const partes = limpio.split('.');
                    if (partes.length > 2) {
                        limpio = partes[0] + '.' + partes.slice(1).join('');
                    }
                    if (this.value !== limpio) this.value = limpio;
                });
            }

            if (campo.type === 'date') {
                const restr = String(campo.fecha_restriccion || 'ninguna').trim().toLowerCase();
                if (restr === 'no_futuras') $input.attr('max', hoyISO);
                else if (restr === 'no_pasadas') $input.attr('min', hoyISO);

                if (restr === 'no_futuras' || restr === 'no_pasadas') {
                    const validarFechaRestr = function () {
                        const raw = String($input.val() || '').trim();
                        let msg = '';
                        if (raw) {
                            if (restr === 'no_futuras' && raw > hoyISO) {
                                msg = 'No se permiten fechas futuras.';
                            } else if (restr === 'no_pasadas' && raw < hoyISO) {
                                msg = 'No se permiten fechas anteriores a hoy.';
                            }
                        }
                        if ($input[0] && typeof $input[0].setCustomValidity === 'function') {
                            $input[0].setCustomValidity(msg);
                        }
                        $input.toggleClass('is-invalid', Boolean(msg));
                        let $fb = $input.siblings('.invalid-feedback-fecha');
                        if (msg) {
                            if (!$fb.length) {
                                $fb = $('<small class="text-danger d-block invalid-feedback-fecha"></small>');
                                $input.after($fb);
                            }
                            $fb.text(msg).show();
                        } else if ($fb.length) {
                            $fb.hide();
                        }
                    };
                    $input.on('change blur', validarFechaRestr);
                }
            }

            const validaNum = campo.type === 'number' && !esCalculado;
            const validaEdad = campo.type === 'date' && campo.date_accion === 'edad';
            if ((validaNum || validaEdad) && (campo.min !== '' && campo.min !== undefined || campo.max !== '' && campo.max !== undefined)) {
                $input.on('change blur', function () {
                    const rawVal = $(this).val();
                    if (rawVal === '' || rawVal === null) {
                        if (!$(this).siblings('.invalid-feedback-fecha:visible').length) {
                            $(this).removeClass('is-invalid');
                        }
                        return;
                    }
                    let val = parseFloat(rawVal);
                    let mensajeExtra = '';
                    if (validaEdad) {
                        const cumple = parsearFechaISO(rawVal);
                        if (!cumple || cumple.getFullYear() < 1900) return;
                        const hoy = new Date();
                        let edad = hoy.getFullYear() - cumple.getFullYear();
                        const m = hoy.getMonth() - cumple.getMonth();
                        if (m < 0 || (m === 0 && hoy.getDate() < cumple.getDate())) edad--;
                        val = edad;
                        mensajeExtra = ' (edad)';
                    }
                    let hayError = false;
                    if (campo.min !== '' && campo.min !== undefined && val < parseFloat(campo.min)) {
                        alert(`El valor${mensajeExtra} es ${val}. El mínimo permitido es ${campo.min}.`);
                        hayError = true;
                    } else if (campo.max !== '' && campo.max !== undefined && val > parseFloat(campo.max)) {
                        alert(`El valor${mensajeExtra} es ${val}. El máximo permitido es ${campo.max}.`);
                        hayError = true;
                    }
                    if (hayError) {
                        $(this).val('').addClass('is-invalid');
                        if (validaEdad) $(this).siblings('.badge-edad').remove();
                    } else if (!$(this).siblings('.invalid-feedback-fecha:visible').length) {
                        $(this).removeClass('is-invalid');
                    }
                });
            }

            if (!esEdicion) {
                if (campo.type === 'date' && esActivo(campo.fecha_hoy_auto) && !$input.val()) {
                    $input.val(hoyISO);
                } else if ((campo.type === 'text' || (campo.type === 'number' && !esCalculado)) && campo.valor_defecto !== undefined && campo.valor_defecto !== '' && !$input.val()) {
                    const defVal = campo.type === 'text' && esActivo(campo.solo_mayusculas)
                        ? String(campo.valor_defecto).toUpperCase()
                        : String(campo.valor_defecto);
                    $input.val(defVal);
                }
            }
        });

        if (valoresIniciales) {
            campos.forEach(campo => {
                if (campo && campo.name && Object.prototype.hasOwnProperty.call(valoresIniciales, campo.name)) {
                    restaurarValorCampo($form, campo, valoresIniciales[campo.name]);
                }
            });
        }

        if (selectsCatalogo.length > 0) {
            selectsCatalogo.forEach(item => {
                item.$select.empty().append('<option value="">Cargando catálogo ASIC...</option>');
            });
            obtenerCatalogosASIC().then(function (catalogos) {
                selectsCatalogo.forEach(item => {
                    const lista = Array.isArray(catalogos[item.clave]) ? catalogos[item.clave] : [];
                    const valorGuardado = valoresIniciales && Object.prototype.hasOwnProperty.call(valoresIniciales, item.name)
                        ? String(valoresIniciales[item.name] || '')
                        : '';
                    item.$select.empty().append('<option value="">-- Seleccione --</option>');
                    lista.forEach(op => {
                        item.$select.append(`<option value="${esc(op)}">${esc(op)}</option>`);
                    });
                    if (valorGuardado) {
                        if (item.$select.find('option').filter(function () { return $(this).val() === valorGuardado; }).length === 0) {
                            item.$select.append(`<option value="${esc(valorGuardado)}">${esc(valorGuardado)}</option>`);
                        }
                        item.$select.val(valorGuardado);
                    }
                    item.$select.trigger('change');
                });
            });
        }

        function aplicarTrabajadorEnFormulario(t, $estadoOrigen) {
            if (!t) return;
            Object.keys(destinosTrabajador).forEach(rol => {
                const valor = t[rol] || '';
                destinosTrabajador[rol].forEach($dest => {
                    $dest.data('asicSilencioAuto', true);
                    $dest.val(valor).trigger('input').trigger('change');
                    $dest.data('asicSilencioAuto', false);
                });
            });
            if ($estadoOrigen && $estadoOrigen.length) {
                const detalle = [t.cedula ? `V-${String(t.cedula).replace(/\D+/g, '')}` : '', t.cargo || '']
                    .filter(Boolean)
                    .join(' · ');
                const resumen = detalle ? `${t.nombre_completo} (${detalle})` : t.nombre_completo;
                $estadoOrigen
                    .removeClass('text-muted text-danger')
                    .addClass('text-success font-weight-bold')
                    .text(`Personal ASIC: ${resumen}`);
            }
        }

        buscadoresTrabajador.forEach(item => {
            const $inp = item.$input;
            const rol = item.rol;
            if (!$inp || !$inp.length) return;

            let $wrap = $inp.parent('.asic-autocomplete-wrap');
            if (!$wrap.length) {
                $inp.wrap('<div class="asic-autocomplete-wrap" style="position:relative;"></div>');
                $wrap = $inp.parent('.asic-autocomplete-wrap');
            }

            let $menu = $wrap.children('.asic-autocomplete-menu');
            if (!$menu.length) {
                $menu = $(
                    '<div class="asic-autocomplete-menu list-group shadow-sm" ' +
                    'style="display:none; position:absolute; top:100%; left:0; right:0; z-index:1070; max-height:220px; overflow-y:auto; margin-top:2px; border:1px solid #cbd5e1; border-radius:6px; background:#fff;"></div>'
                );
                $wrap.append($menu);
            }

            let $estado = $wrap.next('.asic-autofill-status');
            if (!$estado.length) {
                $estado = $('<small class="asic-autofill-status d-block mt-1 text-muted"></small>');
                $wrap.after($estado);
            }

            let timerAuto = null;
            let reqSeq = 0;
            let resultadosActuales = [];
            let indiceActivo = -1;
            let ultimaExacta = '';

            function cerrarMenu() {
                $menu.hide().empty();
                resultadosActuales = [];
                indiceActivo = -1;
            }

            function resaltarOpcion(idx) {
                const $ops = $menu.children('.asic-auto-item');
                $ops.removeClass('active');
                if (idx >= 0 && idx < $ops.length) {
                    indiceActivo = idx;
                    $ops.eq(idx).addClass('active');
                } else {
                    indiceActivo = -1;
                }
            }

            function seleccionarTrabajador(t) {
                cerrarMenu();
                ultimaExacta = String(t.cedula || '').replace(/\D+/g, '');
                aplicarTrabajadorEnFormulario(t, $estado);
            }

            function pintarMenu(lista) {
                $menu.empty();
                resultadosActuales = Array.isArray(lista) ? lista : [];
                indiceActivo = -1;
                if (!resultadosActuales.length) {
                    $menu.hide();
                    return;
                }
                resultadosActuales.forEach((t, idx) => {
                    const sub = [t.cedula ? `C.I. ${t.cedula}` : '', t.cargo || '', t.ubicacion || '']
                        .filter(Boolean)
                        .join(' · ');
                    const $btn = $(
                        `<button type="button" class="list-group-item list-group-item-action py-2 px-3 text-left asic-auto-item" data-idx="${idx}" style="border-left:0; border-right:0; font-size:0.88rem; cursor:pointer;">` +
                        `<div class="font-weight-bold">${esc(t.nombre_completo || t.cedula)}</div>` +
                        (sub ? `<div class="small text-muted">${esc(sub)}</div>` : '') +
                        `</button>`
                    );
                    $btn.on('mousedown', function (e) {
                        e.preventDefault();
                        seleccionarTrabajador(t);
                    });
                    $menu.append($btn);
                });
                $menu.show();
            }

            function consultarEnVivo(esBlur) {
                if ($inp.data('asicSilencioAuto')) return;
                const texto = String($inp.val() || '').trim();
                const digitos = texto.replace(/\D+/g, '');

                if (rol === 'buscar_cedula' && esBlur && digitos.length >= 6 && digitos.length <= 9) {
                    if (digitos === ultimaExacta) {
                        cerrarMenu();
                        return;
                    }
                    const miSeq = ++reqSeq;
                    $estado.removeClass('text-success text-danger').addClass('text-muted').text('Buscando en nómina ASIC...');
                    $.get('/api/planillas/trabajador-por-cedula/', { cedula: digitos })
                        .done(function (res) {
                            if (miSeq !== reqSeq) return;
                            if (res && res.status === 'ok' && res.encontrado && res.trabajador) {
                                seleccionarTrabajador(res.trabajador);
                            } else {
                                cerrarMenu();
                                $estado.removeClass('text-success text-danger').addClass('text-muted')
                                    .text('Cédula no registrada en nómina ASIC (puedes completar manualmente).');
                            }
                        })
                        .fail(function () {
                            if (miSeq !== reqSeq) return;
                            $estado.removeClass('text-success').addClass('text-muted').text('');
                        });
                    return;
                }

                if (texto.length < 2) {
                    cerrarMenu();
                    $estado.removeClass('text-success text-danger').addClass('text-muted').text('');
                    ultimaExacta = '';
                    return;
                }

                const miSeq = ++reqSeq;
                $estado.removeClass('text-success text-danger').addClass('text-muted').text('Buscando en nómina ASIC...');
                $.get('/api/planillas/trabajador-por-cedula/', { q: texto })
                    .done(function (res) {
                        if (miSeq !== reqSeq) return;
                        const lista = (res && res.status === 'ok' && Array.isArray(res.resultados)) ? res.resultados : [];
                        if (!lista.length) {
                            cerrarMenu();
                            $estado.removeClass('text-success text-danger').addClass('text-muted')
                                .text('Sin coincidencias en nómina ASIC (puedes completar manualmente).');
                            return;
                        }
                        if (
                            rol === 'buscar_cedula' &&
                            digitos.length >= 6 &&
                            lista.length === 1 &&
                            String(lista[0].cedula || '').replace(/\D+/g, '') === digitos
                        ) {
                            seleccionarTrabajador(lista[0]);
                            return;
                        }
                        $estado.removeClass('text-success text-danger').addClass('text-muted')
                            .text(`${lista.length} coincidencia${lista.length === 1 ? '' : 's'} en nómina ASIC (selecciona una).`);
                        pintarMenu(lista);
                    })
                    .fail(function () {
                        if (miSeq !== reqSeq) return;
                        cerrarMenu();
                        $estado.removeClass('text-success').addClass('text-muted').text('');
                    });
            }

            $inp.on('input', function () {
                if ($inp.data('asicSilencioAuto')) return;
                ultimaExacta = '';
                clearTimeout(timerAuto);
                const val = String(this.value || '').trim();
                if (val.length < 2) {
                    cerrarMenu();
                    $estado.text('');
                    return;
                }
                timerAuto = setTimeout(function () { consultarEnVivo(false); }, 240);
            });

            $inp.on('keydown', function (e) {
                if (!$menu.is(':visible') || !resultadosActuales.length) return;
                if (e.key === 'ArrowDown') {
                    e.preventDefault();
                    resaltarOpcion((indiceActivo + 1) % resultadosActuales.length);
                } else if (e.key === 'ArrowUp') {
                    e.preventDefault();
                    resaltarOpcion((indiceActivo - 1 + resultadosActuales.length) % resultadosActuales.length);
                } else if (e.key === 'Enter') {
                    e.preventDefault();
                    const elegido = resultadosActuales[indiceActivo >= 0 ? indiceActivo : 0];
                    if (elegido) seleccionarTrabajador(elegido);
                } else if (e.key === 'Escape') {
                    cerrarMenu();
                }
            });

            $inp.on('blur', function () {
                setTimeout(function () {
                    cerrarMenu();
                    if (rol === 'buscar_cedula') consultarEnVivo(true);
                }, 160);
            });
        });

        function resolverValor(ref) {
            if (ref === null || ref === undefined) return 0;
            const s = String(ref).trim();
            if (!s) return 0;
            const clave = s.toLowerCase();
            if (mapaVariables[clave]) {
                const v = parseFloat($form.find(`[name="${mapaVariables[clave]}"]`).val());
                return Number.isNaN(v) ? 0 : v;
            }
            const literal = parseFloat(s.replace(',', '.'));
            return Number.isFinite(literal) ? literal : 0;
        }

        function resolverFecha(ref) {
            const s = String(ref || '').trim();
            if (!s) return null;
            const clave = s.toLowerCase();
            if (clave === 'hoy' || clave === 'today') return parsearFechaISO(hoyISO);
            if (mapaVariables[clave]) {
                const raw = $form.find(`[name="${mapaVariables[clave]}"]`).val();
                return parsearFechaISO(raw);
            }
            return parsearFechaISO(s);
        }

        function campoTieneValor(ref) {
            const s = String(ref || '').trim();
            if (!s) return false;
            const clave = s.toLowerCase();
            if (mapaVariables[clave]) {
                const raw = $form.find(`[name="${mapaVariables[clave]}"]`).val();
                return raw !== '' && raw !== null && raw !== undefined && !Number.isNaN(parseFloat(raw));
            }
            return Number.isFinite(parseFloat(s.replace(',', '.')));
        }

        campos.forEach(campo => {
            if (!campo || !campo.name) return;
            const $targetInput = $form.find(`[name="${campo.name}"]`);

            if (campo.type === 'number' && campo.math_accion === 'calcular') {
                const op = String(campo.math_operacion || 'suma').trim().toLowerCase();

                const runMath = () => {
                    let res = 0;
                    if (op === 'suma_lista' || op === 'promedio_lista') {
                        const refs = String(campo.math_vars_multi || '').split(',').map(s => s.trim()).filter(Boolean);
                        const valores = refs.map(resolverValor);
                        const suma = valores.reduce((acc, x) => acc + x, 0);
                        res = op === 'promedio_lista' ? (valores.length ? suma / valores.length : 0) : suma;
                    } else if (op === 'dias_entre') {
                        const fA = resolverFecha(campo.math_var_a);
                        const fB = resolverFecha(campo.math_var_b);
                        if (!fA || !fB) {
                            if ($targetInput.val() !== '') $targetInput.val('').trigger('change');
                            return;
                        }
                        res = Math.round((fB.getTime() - fA.getTime()) / 86400000);
                    } else {
                        const a = resolverValor(campo.math_var_a);
                        const b = resolverValor(campo.math_var_b);
                        switch (op) {
                            case 'suma': res = a + b; break;
                            case 'resta': res = a - b; break;
                            case 'multi': res = a * b; break;
                            case 'div': res = b !== 0 ? a / b : 0; break;
                            case 'promedio': res = (a + b) / 2; break;
                            case 'porcentaje_de': res = (a * b) / 100; break;
                            case 'porcentaje_sobre': res = b !== 0 ? (a / b) * 100 : 0; break;
                            case 'max': res = Math.max(a, b); break;
                            case 'min': res = Math.min(a, b); break;
                            case 'potencia': res = Math.pow(a, b); break;
                            case 'modulo': res = b !== 0 ? a % b : 0; break;
                            default: res = a + b; break;
                        }
                    }
                    const redondeado = Number.isFinite(res) ? Math.round(res * 100) / 100 : 0;
                    if (String($targetInput.val()) !== String(redondeado)) {
                        $targetInput.val(redondeado).trigger('change');
                    }
                };

                if (op === 'suma_lista' || op === 'promedio_lista') {
                    const escuchados = new Set();
                    String(campo.math_vars_multi || '').split(',').forEach(ref => {
                        const key = ref.trim().toLowerCase();
                        if (key && mapaVariables[key] && !escuchados.has(key)) {
                            escuchados.add(key);
                            $form.find(`[name="${mapaVariables[key]}"]`).on('input change', runMath);
                        }
                    });
                } else {
                    const keyA = String(campo.math_var_a || '').trim().toLowerCase();
                    const keyB = String(campo.math_var_b || '').trim().toLowerCase();
                    if (mapaVariables[keyA]) {
                        $form.find(`[name="${mapaVariables[keyA]}"]`).on('input change', runMath);
                    }
                    if (mapaVariables[keyB] && keyB !== keyA) {
                        $form.find(`[name="${mapaVariables[keyB]}"]`).on('input change', runMath);
                    }
                }
                setTimeout(runMath, 120);
            }

            if (campo.type === 'text' && campo.rango_accion === 'clasificador') {
                const reglasRaw = campo.rango_reglas || '';
                const varOrigenKey = String(campo.rango_var_origen || '').trim().toLowerCase();

                if (varOrigenKey && mapaVariables[varOrigenKey]) {
                    const $origen = $form.find(`[name="${mapaVariables[varOrigenKey]}"]`);
                    const runDesdeOrigen = () => {
                        if (!campoTieneValor(varOrigenKey)) {
                            $targetInput.val('');
                            return;
                        }
                        const res = clasificarNumero($origen.val(), reglasRaw);
                        if ($targetInput.val() !== res) {
                            $targetInput.val(res).trigger('change');
                        }
                    };
                    $origen.on('input change', runDesdeOrigen);
                    setTimeout(runDesdeOrigen, 160);
                } else {
                    const runManual = () => {
                        const currentVal = $targetInput.val();
                        if (!currentVal || Number.isNaN(parseFloat(currentVal))) return;
                        const resultado = clasificarNumero(currentVal, reglasRaw);
                        if (resultado && resultado !== currentVal) {
                            $targetInput.val(resultado).trigger('change');
                        }
                    };
                    $targetInput.on('change blur', runManual);
                    setTimeout(runManual, 160);
                }
            }

            if (campo.type === 'date' && campo.date_accion === 'edad') {
                const runEdad = function () {
                    const v = $targetInput.val();
                    if (!v) {
                        $targetInput.siblings('.badge-edad').remove();
                        return;
                    }
                    const h = new Date();
                    const c = parsearFechaISO(v);
                    if (!c) return;
                    let e = h.getFullYear() - c.getFullYear();
                    if (h.getMonth() < c.getMonth() || (h.getMonth() === c.getMonth() && h.getDate() < c.getDate())) e--;
                    const $b = $targetInput.siblings('.badge-edad');
                    if ($b.length === 0) $targetInput.after(`<span class="badge badge-info ml-2 badge-edad">${e} años</span>`);
                    else $b.text(`${e} años`);
                };
                $targetInput.on('change', runEdad);
                setTimeout(runEdad, 120);
            }
        });

        const camposCondicionales = [];
        campos.forEach((campo, idx) => {
            if (!campo || !String(campo.cond_campo || '').trim()) return;
            const $cont = obtenerContenedorCampo($form, campo, idx);
            if ($cont && $cont.length) {

                $cont.find('input, select, textarea').each(function () {
                    if ($(this).prop('required')) {
                        $(this).attr('data-cond-orig-req', '1');
                    }
                });
                camposCondicionales.push({ campo: campo, $cont: $cont });
            }
        });

        function aplicarVisibilidadCondicional() {
            camposCondicionales.forEach(item => {
                const visible = evaluarCondicion($form, item.campo);
                const $cont = item.$cont;
                const $controles = $cont.find('input, select, textarea');
                if (visible) {
                    $cont.show();
                    $controles.each(function () {
                        $(this).prop('disabled', false);
                        if ($(this).attr('data-cond-orig-req') === '1') {
                            $(this).prop('required', true);
                        }
                    });
                } else {
                    $cont.hide();
                    $controles.each(function () {
                        $(this).prop('required', false).prop('disabled', true).removeClass('is-invalid');
                        if (typeof this.setCustomValidity === 'function') {
                            this.setCustomValidity('');
                        }
                    });
                    $cont.find('.invalid-feedback-formato, .invalid-feedback-fecha').hide();
                }
            });
        }

        if (camposCondicionales.length > 0) {
            $form.on('input change', 'input, select, textarea', aplicarVisibilidadCondicional);
            aplicarVisibilidadCondicional();
        }
    }

    window.ASICMotorPlanillas = {
        iniciarLogicaExcel: iniciarLogicaExcel,
        clasificarNumero: clasificarNumero,
        parsearReglasRangos: parsearReglasRangos,
        formatearUnidad: formatearUnidad,
        obtenerCatalogosASIC: obtenerCatalogosASIC,
    };
})(window, jQuery);

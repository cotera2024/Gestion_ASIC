jQuery(function ($) {
    'use strict';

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

    function textoPlano(html) {
        return String(html || '').replace(/<[^>]*>/g, '').replace(/\s+/g, ' ').trim();
    }

    function notificar(tipo, titulo, mensaje) {
        if (typeof window.showToast === 'function') {
            window.showToast(tipo, titulo || '', mensaje || '');
        } else if (typeof window.avisar === 'function') {
            window.avisar(mensaje || titulo, tipo === 'error' ? 'danger' : tipo);
        } else {
            alert(mensaje || titulo);
        }
    }

    var fbEditor = document.getElementById('fb-editor');
    if (!fbEditor) return;

    var cambiosSinGuardar = false;
    var guardandoAhora = false;

    var opcionesCondIniciales = { '': 'Mostrar siempre' };
    if (Array.isArray(window.CAMPOS_EXISTENTES)) {
        window.CAMPOS_EXISTENTES.forEach(function (f) {
            if (f && f.name && !['header', 'paragraph'].includes(f.type)) {
                opcionesCondIniciales[f.name] = textoPlano(f.label) || f.name;
            }
        });
    }

    var _condAttrs = {
        cond_campo: {
            label: 'Mostrar solo si el campo...',
            type: 'select',
            options: Object.assign({}, opcionesCondIniciales),
            value: '',
        },
        cond_operador: {
            label: 'Condición',
            type: 'select',
            options: {
                igual: 'Es igual a',
                distinto: 'Es distinto de',
                contiene: 'Contiene el texto',
                no_vacio: 'Tiene algún valor',
            },
            value: 'igual',
        },
        cond_valor: {
            label: 'Valor que activa este campo',
            value: '',
            placeholder: 'Ej: Sí, Otro, Egresado',
        },
    };

    var _helpAttrs = {
        help_active: { label: 'Mostrar Ayuda al Usuario', type: 'checkbox', value: false },
        help_text: { label: 'Texto de Ayuda', type: 'textarea', value: '' },
    };

    var fbOptions = {
        i18n: {
            locale: 'es-ES',
            location: window.FORMBUILDER_LANG_PATH,
            override: {
                'es-ES': {
                    number: 'Cálculo / Número',
                    date: 'Fecha Inteligente',
                    text: 'Texto / Clasificador',
                    textarea: 'Párrafo Largo',
                    select: 'Lista / Catálogo ASIC',
                    header: 'Título / Sección',
                    paragraph: 'Instrucción / Nota',
                },
            },
        },
        disabledActionButtons: ['data', 'save', 'clear'],
        disableFields: ['autocomplete', 'file', 'button', 'hidden'],
        disabledAttrs: [
            'access', 'className', 'subtype', 'name', 'value', 'maxlength',
            'rows', 'style', 'multiple', 'step', 'toggle', 'description', 'inline', 'placeholder',
        ],
        typeUserAttrs: {
            number: Object.assign(
                {
                    excel_id: {
                        label: 'Nombre de Variable (Único)',
                        value: '',
                        placeholder: 'Ej: peso, talla',
                        description: 'Usa este nombre en otros cálculos.',
                    },
                    math_accion: {
                        label: 'Tipo de Dato',
                        type: 'select',
                        options: {
                            nada: 'Dato Manual (Usuario escribe)',
                            calcular: 'Dato Calculado (Automático)',
                        },
                        value: 'nada',
                    },
                    math_operacion: {
                        label: 'Operación Matemática',
                        type: 'select',
                        options: {
                            suma: 'Sumar (A + B)',
                            resta: 'Restar (A - B)',
                            multi: 'Multiplicar (A * B)',
                            div: 'Dividir (A / B)',
                            promedio: 'Promedio ((A + B) / 2)',
                            porcentaje_de: 'Porcentaje (A % de B)',
                            porcentaje_sobre: 'Qué % es A de B ((A / B) * 100)',
                            suma_lista: 'Sumar varias variables (lista)',
                            promedio_lista: 'Promedio de varias variables (lista)',
                            dias_entre: 'Días entre dos fechas (Fecha B - Fecha A)',
                            max: 'Mayor (entre A y B)',
                            min: 'Menor (entre A y B)',
                            potencia: 'Potencia (A elevado a B)',
                            modulo: 'Módulo (Residuo de A / B)',
                        },
                        value: 'suma',
                    },
                    math_var_a: {
                        label: 'Variable A (o número fijo / Fecha A)',
                        value: '',
                        placeholder: 'Ej: peso, 100 o fecha_inicio',
                    },
                    math_var_b: {
                        label: 'Variable B (o número fijo / Fecha B)',
                        value: '',
                        placeholder: 'Ej: talla, 2, fecha_fin o HOY',
                    },
                    math_vars_multi: {
                        label: 'Lista de Variables (separadas por coma)',
                        value: '',
                        placeholder: 'Ej: nota1, nota2, nota3',
                        description: 'Escribe los nombres de variable separados por comas.',
                    },
                    valor_defecto: {
                        label: 'Valor por Defecto (Opcional)',
                        value: '',
                        placeholder: 'Ej: 0 o 1',
                    },
                    unidad_texto: {
                        label: 'Unidad Visual (Opcional)',
                        value: '',
                        placeholder: 'Ej: kg, %, Bs., días',
                    },
                    unidad_posicion: {
                        label: 'Posición de la Unidad',
                        type: 'select',
                        options: {
                            sufijo: 'Después del número (Ej: 70 kg)',
                            prefijo: 'Antes del número (Ej: Bs. 150)',
                        },
                        value: 'sufijo',
                    },
                    valor_unico: {
                        label: 'No permitir valores repetidos (Único)',
                        type: 'checkbox',
                        value: false,
                    },
                },
                _condAttrs,
                _helpAttrs
            ),
            text: Object.assign(
                {
                    rango_accion: {
                        label: 'Tipo de Texto',
                        type: 'select',
                        options: {
                            manual: 'Texto Manual',
                            clasificador: 'Clasificador Automático (Rangos)',
                        },
                        value: 'manual',
                    },
                    formato_texto: {
                        label: 'Formato y Validación',
                        type: 'select',
                        options: {
                            libre: 'Texto Libre',
                            cedula: 'Cédula Venezolana',
                            telefono: 'Teléfono Venezolano',
                            correo: 'Correo Electrónico',
                        },
                        value: 'libre',
                    },
                    trabajador_auto: {
                        label: 'Autocompletado Personal ASIC',
                        type: 'select',
                        options: {
                            ninguno: 'Sin autocompletado',
                            buscar_cedula: 'Cédula de Trabajador (busca y autocompleta)',
                            nombre_completo: 'Nombre de Trabajador (busca y autocompleta)',
                            cargo: 'Cargo (se autocompleta)',
                            ubicacion: 'Ubicación Física (se autocompleta)',
                            telefono: 'Teléfono (se autocompleta)',
                            correo: 'Correo (se autocompleta)',
                        },
                        value: 'ninguno',
                    },
                    valor_defecto: {
                        label: 'Valor por Defecto (Opcional)',
                        value: '',
                        placeholder: 'Ej: CDI Central',
                    },
                    solo_mayusculas: {
                        label: 'Convertir a MAYÚSCULAS automáticamente',
                        type: 'checkbox',
                        value: false,
                    },
                    valor_unico: {
                        label: 'No permitir valores repetidos (Único)',
                        type: 'checkbox',
                        value: false,
                    },
                    rango_var_origen: {
                        label: 'Leer desde Variable (Opcional)',
                        value: '',
                        placeholder: 'Ej: imc, temp (vacío = manual)',
                        description: 'Si indicas una variable numérica, clasificará su resultado automáticamente.',
                    },
                    rango_reglas: {
                        label: 'Reglas (Rangos)',
                        type: 'textarea',
                        value: '',
                        description: 'Configura los rangos con los botones.',
                    },
                },
                _condAttrs,
                _helpAttrs
            ),
            date: Object.assign(
                {
                    excel_id: {
                        label: 'Nombre de Variable (Opcional)',
                        value: '',
                        placeholder: 'Ej: fecha_inicio',
                        description: 'Úsala en "Días entre dos fechas" de Cálculo / Número.',
                    },
                    date_accion: {
                        label: 'Acción',
                        type: 'select',
                        options: { nada: 'Solo Fecha', edad: 'Calcular Edad' },
                        value: 'nada',
                    },
                    fecha_hoy_auto: {
                        label: 'Cargar fecha de hoy automáticamente',
                        type: 'checkbox',
                        value: false,
                    },
                    fecha_restriccion: {
                        label: 'Restricción de Fechas',
                        type: 'select',
                        options: {
                            ninguna: 'Permitir cualquier fecha',
                            no_futuras: 'No permitir fechas futuras',
                            no_pasadas: 'No permitir fechas pasadas',
                        },
                        value: 'ninguna',
                    },
                },
                _condAttrs,
                _helpAttrs
            ),
            select: Object.assign(
                {
                    catalogo_asic: {
                        label: 'Fuente de Opciones',
                        type: 'select',
                        options: {
                            manual: 'Opciones Manuales (definidas abajo)',
                            cargos: 'Catálogo ASIC: Cargos',
                            ubicaciones: 'Catálogo ASIC: Ubicaciones Físicas',
                            dependencias: 'Catálogo ASIC: Dependencias',
                            grados: 'Catálogo ASIC: Grados de Instrucción',
                            tipos_personal: 'Catálogo ASIC: Tipos de Personal',
                            estatus: 'Catálogo ASIC: Estatus Laboral',
                        },
                        value: 'manual',
                    },
                },
                _condAttrs,
                _helpAttrs
            ),
            textarea: Object.assign({}, _condAttrs, _helpAttrs),
            'checkbox-group': Object.assign({}, _condAttrs, _helpAttrs),
            'radio-group': Object.assign({}, _condAttrs, _helpAttrs),
            header: Object.assign({}, _condAttrs),
            paragraph: Object.assign({}, _condAttrs),
        },

        onAddFieldAfter: function () {
            cambiosSinGuardar = true;
        },

        onOpenFieldEdit: function (editPanel) {
            var $panel = $(editPanel);
            var $campoPadre = $panel.closest('.form-field');
            var miCampoName = String($campoPadre.find('input.fld-name').val() || '');
            var miIndice = $campoPadre.index();

            var currentData = [];
            try {
                currentData = JSON.parse(formBuilder.actions.getData('json') || '[]');
            } catch (e) {
                currentData = [];
            }

            var otrasVariables = [];
            var todasVariables = [];
            var mapaOpcionesPorCampo = {};
            var miCampoData = null;

            currentData.forEach(function (f, idx) {
                if (miCampoName && String(f.name || '') === miCampoName) {
                    miCampoData = f;
                } else if (!miCampoName && idx === miIndice) {
                    miCampoData = f;
                }
                var vid = String(f.excel_id || '').trim();
                if (vid) {
                    todasVariables.push(vid);
                    if (String(f.name || '') !== miCampoName) {
                        otrasVariables.push(vid.toLowerCase());
                    }
                }
                if (f.name && Array.isArray(f.values) && f.values.length) {
                    mapaOpcionesPorCampo[f.name] = f.values.map(function (v) {
                        return v.value !== undefined && v.value !== '' ? v.value : v.label;
                    }).filter(Boolean);
                }
            });

            var $dataList = $('#detected-variables');
            if ($dataList.length === 0) {
                $('body').append('<datalist id="detected-variables"></datalist>');
                $dataList = $('#detected-variables');
            } else {
                $dataList.empty();
            }
            todasVariables.forEach(function (v) {
                $dataList.append(`<option value="${esc(v)}"></option>`);
            });
            $panel.find('input[name="math_var_a"], input[name="math_var_b"], input[name="rango_var_origen"]').attr('list', 'detected-variables');

            var $idInput = $panel.find('input[name="excel_id"]');
            if ($idInput.length > 0) {
                $panel.find('.var-error-msg').remove();
                var $errorMsg = $('<div class="var-error-msg text-danger small mt-1" style="display:none;">Variable duplicada. Elige otro nombre.</div>');
                $idInput.after($errorMsg);
                $idInput.off('input.asicBuilder').on('input.asicBuilder', function () {
                    cambiosSinGuardar = true;
                    var val = String($(this).val() || '').trim().toLowerCase();
                    var esDuplicada = Boolean(val && otrasVariables.includes(val));
                    $(this).toggleClass('input-error is-invalid', esDuplicada);
                    $errorMsg.toggle(esDuplicada);
                });
                $idInput.trigger('input.asicBuilder');
            }

            var $selectMath = $panel.find('select[name="math_accion"]');
            var $selectOp = $panel.find('select[name="math_operacion"]');
            if ($selectMath.length > 0) {
                function toggleMathFields() {
                    var val = $selectMath.val();
                    var op = $selectOp.val() || 'suma';
                    var esLista = op === 'suma_lista' || op === 'promedio_lista';
                    var esDias = op === 'dias_entre';
                    var $minWrap = $panel.find('.min-wrap');
                    var $maxWrap = $panel.find('.max-wrap');
                    var $defWrap = $panel.find('.valor_defecto-wrap');
                    var $inputMin = $panel.find('input[name="min"]');
                    var $inputMax = $panel.find('input[name="max"]');

                    if (val === 'nada') {
                        $panel.find('.math_operacion-wrap, .math_var_a-wrap, .math_var_b-wrap, .math_vars_multi-wrap').hide();
                        $minWrap.show();
                        $maxWrap.show();
                        $defWrap.show();
                        if ($inputMax.val() === '999999999999999') $inputMax.val('');
                    } else {
                        $panel.find('.math_operacion-wrap').show();
                        $panel.find('.math_vars_multi-wrap').toggle(esLista);
                        $panel.find('.math_var_a-wrap, .math_var_b-wrap').toggle(!esLista);
                        $minWrap.hide();
                        $maxWrap.hide();
                        $defWrap.hide();
                        $inputMin.val('');
                        $inputMax.val('');

                        if (esDias) {
                            $panel.find('input[name="math_var_a"]').attr('placeholder', 'Variable fecha inicio (ej: fecha_inicio o HOY)');
                            $panel.find('input[name="math_var_b"]').attr('placeholder', 'Variable fecha fin (ej: fecha_fin o HOY)');
                        } else {
                            $panel.find('input[name="math_var_a"]').attr('placeholder', 'Ej: peso o 100');
                            $panel.find('input[name="math_var_b"]').attr('placeholder', 'Ej: talla o 2');
                        }
                    }
                }
                $selectMath.off('change.asicBuilder').on('change.asicBuilder', function () {
                    cambiosSinGuardar = true;
                    toggleMathFields();
                });
                $selectOp.off('change.asicBuilder').on('change.asicBuilder', function () {
                    cambiosSinGuardar = true;
                    toggleMathFields();
                });
                setTimeout(toggleMathFields, 50);
            }

            var $unidadInput = $panel.find('input[name="unidad_texto"]');
            if ($unidadInput.length > 0) {
                function toggleUnidadPos() {
                    $panel.find('.unidad_posicion-wrap').toggle(Boolean(String($unidadInput.val() || '').trim()));
                }
                $unidadInput.off('input.asicBuilder').on('input.asicBuilder', function () {
                    cambiosSinGuardar = true;
                    toggleUnidadPos();
                });
                setTimeout(toggleUnidadPos, 50);
            }

            var $selectTipoTexto = $panel.find('select[name="rango_accion"]');
            if ($selectTipoTexto.length > 0) {
                var $reglasField = $panel.find('.rango_reglas-wrap textarea');
                if ($reglasField.length > 0) {
                    $reglasField.hide();
                    $panel.find('.checkpoint-builder, .btn-add-rule').remove();

                    var $visualContainer = $('<div class="checkpoint-builder"></div>');
                    var $addButton = $('<button type="button" class="btn btn-sm btn-primary btn-add-rule mt-2 mb-3" title="Agregar nueva regla condicional"><i class="fas fa-plus mr-1"></i> Agregar Regla</button>');

                    function updateTextarea() {
                        cambiosSinGuardar = true;
                        var text = '';
                        $visualContainer.find('.checkpoint-row').each(function () {
                            var lim = $(this).find('.limit-input').val();
                            var lab = $(this).find('.label-input').val();
                            if (lim !== '' && lab !== '') text += `${lim}:${lab}\n`;
                        });
                        $reglasField.val(text.trim()).trigger('change');
                    }

                    function addRow(limit, label) {
                        var $row = $(
                            '<div class="checkpoint-row" style="display:flex; align-items:center; gap:5px; margin-bottom:5px;">' +
                            '<span class="font-weight-bold small">Si &lt;=</span>' +
                            '<input type="number" step="any" class="limit-input form-control form-control-sm" placeholder="Ej: 35" style="width:78px;" title="Límite numérico">' +
                            '<span class="small">=</span>' +
                            '<input type="text" class="label-input form-control form-control-sm" placeholder="Ej: Bajo Rango" style="flex:1;" title="Etiqueta resultante">' +
                            '<button type="button" class="checkpoint-btn remove btn btn-sm btn-danger" title="Eliminar regla">&times;</button>' +
                            '</div>'
                        );
                        $row.find('.limit-input').val(limit || '');
                        $row.find('.label-input').val(label || '');
                        $row.find('.remove').on('click', function () {
                            $row.remove();
                            updateTextarea();
                        });
                        $row.find('input').on('input', updateTextarea);
                        $visualContainer.append($row);
                    }

                    var lineas = String($reglasField.val() || '').split('\n');
                    lineas.forEach(function (line) {
                        var idx = line.indexOf(':');
                        if (idx > 0) {
                            addRow(line.slice(0, idx).trim(), line.slice(idx + 1).trim());
                        }
                    });
                    $addButton.on('click', function () { addRow('', ''); });
                    $reglasField.after($visualContainer);
                    $visualContainer.after($addButton);
                }

                function toggleCamposClasificador() {
                    var esClasif = $selectTipoTexto.val() === 'clasificador';
                    $panel.find('.rango_var_origen-wrap, .rango_reglas-wrap, .checkpoint-builder, .btn-add-rule').toggle(esClasif);
                    $panel.find('.formato_texto-wrap, .trabajador_auto-wrap, .valor_unico-wrap, .valor_defecto-wrap, .solo_mayusculas-wrap').toggle(!esClasif);
                }
                $selectTipoTexto.off('change.asicBuilder').on('change.asicBuilder', function () {
                    cambiosSinGuardar = true;
                    toggleCamposClasificador();
                });
                setTimeout(toggleCamposClasificador, 50);
            }

            var $selectCatalogo = $panel.find('select[name="catalogo_asic"]');
            if ($selectCatalogo.length > 0) {
                $panel.find('.asic-catalogo-info').remove();
                var $infoCat = $('<div class="asic-catalogo-info alert alert-info py-2 px-3 small mb-2" style="display:none;"><i class="fas fa-database mr-1"></i> Las opciones se cargarán automáticamente desde el catálogo del ASIC al llenar el formulario.</div>');
                $selectCatalogo.closest('.form-group').after($infoCat);

                function toggleCatalogoAsic() {
                    var esCatalogo = $selectCatalogo.val() && $selectCatalogo.val() !== 'manual';
                    $panel.find('.field-options').toggle(!esCatalogo);
                    $infoCat.toggle(Boolean(esCatalogo));
                }
                $selectCatalogo.off('change.asicBuilder').on('change.asicBuilder', function () {
                    cambiosSinGuardar = true;
                    toggleCatalogoAsic();
                });
                setTimeout(toggleCatalogoAsic, 50);
            }

            var $selectCondCampo = $panel.find('select[name="cond_campo"]');
            var $selectCondOp = $panel.find('select[name="cond_operador"]');
            var $inputCondVal = $panel.find('input[name="cond_valor"]');
            if ($selectCondCampo.length > 0) {
                var valorCondGuardado = String((miCampoData && miCampoData.cond_campo) || $selectCondCampo.val() || '');
                $selectCondCampo.empty().append('<option value="">Mostrar siempre</option>');
                currentData.forEach(function (f) {
                    if (!f || !f.name || ['header', 'paragraph'].includes(f.type)) return;
                    if (miCampoName && f.name === miCampoName) return;
                    var lbl = textoPlano(f.label) || f.name;
                    $selectCondCampo.append(`<option value="${esc(f.name)}">${esc(lbl)}</option>`);
                });
                if (valorCondGuardado && $selectCondCampo.find(`option[value="${valorCondGuardado.replace(/"/g, '\\"')}"]`).length > 0) {
                    $selectCondCampo.val(valorCondGuardado);
                } else {
                    $selectCondCampo.val('');
                }

                var $condList = $('#asic-cond-values');
                if ($condList.length === 0) {
                    $('body').append('<datalist id="asic-cond-values"></datalist>');
                    $condList = $('#asic-cond-values');
                }
                $inputCondVal.attr('list', 'asic-cond-values');

                function actualizarSugerenciasCond() {
                    var campoRef = $selectCondCampo.val();
                    $condList.empty();
                    var ops = mapaOpcionesPorCampo[campoRef] || [];
                    ops.forEach(function (v) {
                        $condList.append(`<option value="${esc(v)}"></option>`);
                    });
                }

                function toggleCondicion() {
                    var activa = Boolean($selectCondCampo.val());
                    var op = $selectCondOp.val() || 'igual';
                    $panel.find('.cond_operador-wrap').toggle(activa);
                    $panel.find('.cond_valor-wrap').toggle(activa && op !== 'no_vacio');
                    actualizarSugerenciasCond();
                }

                $selectCondCampo.off('change.asicBuilder').on('change.asicBuilder', function () {
                    cambiosSinGuardar = true;
                    toggleCondicion();
                });
                $selectCondOp.off('change.asicBuilder').on('change.asicBuilder', function () {
                    cambiosSinGuardar = true;
                    toggleCondicion();
                });
                setTimeout(toggleCondicion, 50);
            }

            var $checkAyuda = $panel.find('input[name="help_active"]');
            if ($checkAyuda.length > 0) {
                function toggleAyuda() {
                    $panel.find('.help_text-wrap').toggle($checkAyuda.is(':checked'));
                }
                $checkAyuda.off('change.asicBuilder').on('change.asicBuilder', function () {
                    cambiosSinGuardar = true;
                    toggleAyuda();
                });
                setTimeout(toggleAyuda, 50);
            }

            var $selectDateAccion = $panel.find('select[name="date_accion"]');
            if ($selectDateAccion.length > 0) {
                function toggleDateLimits() {
                    var esEdad = $selectDateAccion.val() === 'edad';
                    $panel.find('.min-wrap, .max-wrap').toggle(esEdad);
                    if (!esEdad) {
                        $panel.find('input[name="min"]').val('');
                        $panel.find('input[name="max"]').val('');
                    } else if ($panel.find('input[name="max"]').val() === '999999999999999') {
                        $panel.find('input[name="max"]').val('');
                    }
                }
                $selectDateAccion.off('change.asicBuilder').on('change.asicBuilder', function () {
                    cambiosSinGuardar = true;
                    toggleDateLimits();
                });
                setTimeout(toggleDateLimits, 50);
            }
        },
        stickyControls: { enable: true },
    };

    if (window.CAMPOS_EXISTENTES) {
        fbOptions.defaultFields = window.CAMPOS_EXISTENTES;
    }

    var formBuilder = $(fbEditor).formBuilder(fbOptions);

    $('#nombrePlanilla, #carpetaPlanilla').on('input change', function () {
        cambiosSinGuardar = true;
    });

    window.addEventListener('beforeunload', function (e) {
        if (cambiosSinGuardar && !guardandoAhora) {
            e.preventDefault();
            e.returnValue = '';
        }
    });

    function validarCamposCliente(campos) {
        if (!Array.isArray(campos) || campos.length === 0) {
            return 'Agrega al menos un campo al formulario antes de guardar.';
        }
        if (campos.length > 100) {
            return 'El diseño no puede superar los 100 campos.';
        }
        var varsVistas = new Set();
        for (var i = 0; i < campos.length; i++) {
            var c = campos[i] || {};
            var vid = String(c.excel_id || '').trim().toLowerCase();
            if (vid) {
                if (varsVistas.has(vid)) {
                    return `La variable "${c.excel_id}" está duplicada. Cada variable debe ser única.`;
                }
                varsVistas.add(vid);
            }
            if (c.type === 'number' && c.math_accion === 'calcular') {
                var op = String(c.math_operacion || 'suma').trim().toLowerCase();
                if (op === 'suma_lista' || op === 'promedio_lista') {
                    var listaVars = String(c.math_vars_multi || '').split(',').map(function (s) { return s.trim().toLowerCase(); }).filter(Boolean);
                    if (vid && listaVars.includes(vid)) {
                        return `La variable calculada "${c.excel_id}" no puede incluirse a sí misma en la lista.`;
                    }
                } else {
                    var va = String(c.math_var_a || '').trim().toLowerCase();
                    var vb = String(c.math_var_b || '').trim().toLowerCase();
                    if (vid && (vid === va || vid === vb)) {
                        return `La variable calculada "${c.excel_id}" no puede referenciarse a sí misma.`;
                    }
                }
            }
            if (c.cond_campo && c.name && String(c.cond_campo) === String(c.name)) {
                return `El campo "${textoPlano(c.label) || c.name}" no puede depender de sí mismo.`;
            }
        }
        return null;
    }

    $('#btn-vista-previa').on('click', function () {
        var campos = [];
        try {
            campos = JSON.parse(formBuilder.actions.getData('json') || '[]');
        } catch (e) {
            campos = [];
        }
        if (!Array.isArray(campos) || campos.length === 0) {
            notificar('warning', 'Diseño vacío', 'Agrega al menos un campo para probar la vista previa.');
            return;
        }
        var nombre = String($('#nombrePlanilla').val() || '').trim() || 'Vista Previa de Planilla';
        $('#previewPlanillaTitulo').text(nombre);
        var $wrap = $('#preview-render-wrap');
        $wrap.empty().append('<form id="preview-rendered-form"></form>');
        var $form = $('#preview-rendered-form');
        if (typeof $form.formRender === 'function') {
            $form.formRender({
                formData: campos,
                dataType: 'json',
                i18n: { locale: 'es-ES', location: window.FORMBUILDER_LANG_PATH },
            });
            if (window.ASICMotorPlanillas && typeof window.ASICMotorPlanillas.iniciarLogicaExcel === 'function') {
                window.ASICMotorPlanillas.iniciarLogicaExcel($form, campos, {
                    esEdicion: false,
                    permitirAutocompletadoPersonal: true,
                });
            }
            if ($.fn.tooltip) {
                $form.find('[data-toggle="tooltip"]').tooltip();
            }
        }
        $('#modalVistaPreviaPlanilla').modal('show');
    });

    $('#btn-guardar-sql').on('click', function () {
        if (guardandoAhora) return;
        var $btn = $(this);
        var nombre = String($('#nombrePlanilla').val() || '').trim();
        if (!nombre) {
            notificar('warning', 'Falta el nombre', 'Escribe el nombre del formato.');
            $('#nombrePlanilla').trigger('focus');
            return;
        }

        var campos = [];
        try {
            campos = JSON.parse(formBuilder.actions.getData('json') || '[]');
        } catch (e) {
            notificar('error', 'Error', 'No se pudo leer el diseño del formulario.');
            return;
        }

        var errorValidacion = validarCamposCliente(campos);
        if (errorValidacion) {
            notificar('warning', 'Revisa el diseño', errorValidacion);
            return;
        }

        var carpetaVal = $('#carpetaPlanilla').val();
        var htmlOriginal = $btn.html();
        guardandoAhora = true;
        $btn.prop('disabled', true).html('<i class="fas fa-spinner fa-spin mr-2"></i> Guardando...');

        $.ajax({
            url: window.URL_DESTINO_GUARDAR,
            type: 'POST',
            data: JSON.stringify({
                nombre: nombre,
                campos: campos,
                carpeta_id: carpetaVal ? carpetaVal : null,
            }),
            contentType: 'application/json',
            headers: { 'X-CSRFToken': window.CSRF_TOKEN },
            success: function (res) {
                if (res && res.status === 'ok') {
                    cambiosSinGuardar = false;
                    notificar('success', 'Listo', 'Diseño guardado correctamente.');
                    window.location.href = window.URL_LISTAR_PLANILLAS;
                } else {
                    guardandoAhora = false;
                    $btn.prop('disabled', false).html(htmlOriginal);
                    notificar('error', 'No se pudo guardar', (res && res.msg) || 'Error al guardar el diseño.');
                }
            },
            error: function (xhr) {
                guardandoAhora = false;
                $btn.prop('disabled', false).html(htmlOriginal);
                var msg = (xhr.responseJSON && xhr.responseJSON.msg) || 'No se pudo guardar el diseño.';
                notificar('error', 'Error al guardar', msg);
            },
        });
    });
});

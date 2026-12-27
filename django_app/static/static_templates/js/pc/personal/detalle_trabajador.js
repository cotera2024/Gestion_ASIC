(function() {
    var $ = window.jqMaestro || window.jQuery || window.$;
    if ($ && $.fn && $.fn.dataTable) {
        $.fn.dataTable.ext.errMode = 'none';
    }

    window.abrirModalDetalles = function(row) {
        if (!row) return;

        var nombreCompleto = ((row.nombres || '') + ' ' + (row.apellidos || '')).trim();
        $('#det-nombre-completo').text(nombreCompleto || 'Sin Nombre');
        $('#det-cedula').text(row.cedula ? ('V-' + row.cedula) : '-');

        var est = (row.estatus || '').toLowerCase();
        var estText = (row.estatus || 'ACTIVO').toUpperCase();
        var estClass = 'badge-success';
        if (est === 'egresado') estClass = 'badge-secondary';
        else if (est === 'suspendido') estClass = 'badge-warning text-dark';
        else if (est === 'reposo') estClass = 'badge-dark';
        else if (est === 'incapacitado') estClass = 'badge-primary';
        else if (est === 'jubilado') estClass = 'badge-info';
        else if (est === 'fallecido') estClass = 'badge-danger';

        $('#det-estatus').attr('class', 'badge ' + estClass + ' px-2 py-1 shadow-sm ml-1').text(estText);
        $('#det-cargo-header').text(row.cargo_nombre || 'Sin Cargo');

        var tipoPer = row.tipo_personal ? row.tipo_personal.toUpperCase() : 'NO DEFINIDO';
        $('#det-tipo-personal-badge').text(tipoPer);

        var sexo = (row.sexo_display || row.sexo || '').toLowerCase();
        if (sexo.includes('fem') || sexo === 'f') {
            $('#det-avatar-icon').attr('class', 'fas fa-female fa-lg text-white');
            $('#det-sexo').text('Femenino');
        } else if (sexo.includes('masc') || sexo === 'm') {
            $('#det-avatar-icon').attr('class', 'fas fa-male fa-lg text-white');
            $('#det-sexo').text('Masculino');
        } else {
            $('#det-avatar-icon').attr('class', 'fas fa-user-tie fa-lg text-white');
            $('#det-sexo').text(row.sexo_display || '-');
        }

        $('#det-fecha-nacimiento').text(row.fecha_nacimiento_str || '-');
        $('#det-edad').text(row.edad ? (row.edad + ' años') : '-');
        $('#det-telefono').text((row.telefono && row.telefono !== '-') ? row.telefono : 'No registrado');
        $('#det-correo').text((row.correo && row.correo !== '-') ? row.correo : 'No registrado');
        $('#det-direccion').text(row.direccion || 'No registrada');
        $('#det-centro-votacion').text(row.centro_votacion || 'No registrado');

        $('#det-grado').text(row.grado_instruccion_nombre || '-');
        $('#det-cargo').text(row.cargo_nombre || '-');
        $('#det-codigo').text(row.codigo || '-');
        $('#det-dependencia').text(row.dependencia || '-');
        $('#det-ubicacion').text(row.ubicacion_fisica || '-');
        $('#det-funciones').text(row.funciones_descripcion || 'Sin funciones específicas');
        $('#det-fecha-ingreso').text(row.fecha_ingreso_str || '-');
        $('#det-anos-servicio').text((row.años_servicio !== undefined && row.años_servicio !== null) ? (row.años_servicio + ' años') : '-');

        var est = (row.estatus || '').toLowerCase().trim();
        if (est !== 'activo' && est !== '' && (row.motivo_egreso || row.fecha_egreso_str)) {
            $('#det-seccion-estatus-especial').show();
            $('#det-fecha-estatus').text(row.fecha_egreso_str || '-');
            $('#det-motivo-estatus').text(row.motivo_egreso || 'No especificado');

            if (est === 'reposo') {
                $('#det-label-fecha-estatus').html('<i class="fas fa-calendar-alt text-warning mr-1"></i> Fecha de Reposo');
                $('#det-label-motivo-estatus').html('<i class="fas fa-clipboard-check text-warning mr-1"></i> Motivo del Reposo');
            } else if (est === 'fallecido') {
                $('#det-label-fecha-estatus').html('<i class="fas fa-calendar-alt text-danger mr-1"></i> Fecha de Deceso');
                $('#det-label-motivo-estatus').html('<i class="fas fa-heartbeat text-danger mr-1"></i> Causa del Deceso');
            } else if (est === 'jubilado') {
                $('#det-label-fecha-estatus').html('<i class="fas fa-calendar-alt text-info mr-1"></i> Fecha de Jubilación');
                $('#det-label-motivo-estatus').html('<i class="fas fa-certificate text-info mr-1"></i> Motivo / Resolución');
            } else if (est === 'incapacitado') {
                $('#det-label-fecha-estatus').html('<i class="fas fa-calendar-alt text-primary mr-1"></i> Fecha de Incapacidad');
                $('#det-label-motivo-estatus').html('<i class="fas fa-notes-medical text-primary mr-1"></i> Diagnóstico / Causa');
            } else if (est === 'suspendido') {
                $('#det-label-fecha-estatus').html('<i class="fas fa-calendar-alt text-warning mr-1"></i> Fecha de Suspensión');
                $('#det-label-motivo-estatus').html('<i class="fas fa-gavel text-warning mr-1"></i> Motivo de Suspensión');
            } else {
                $('#det-label-fecha-estatus').html('<i class="fas fa-calendar-alt text-secondary mr-1"></i> Fecha de Egreso');
                $('#det-label-motivo-estatus').html('<i class="fas fa-file-alt text-secondary mr-1"></i> Motivo del Egreso');
            }
        } else {
            $('#det-seccion-estatus-especial').hide();
        }

        if (row.codigo_carnet || row.serial_carnet) {
            $('#det-seccion-carnet').show();
            $('#det-carnet-codigo').text(row.codigo_carnet || '-');
            $('#det-carnet-serial').text(row.serial_carnet || '-');
        } else {
            $('#det-seccion-carnet').hide();
        }

        var esCompleto = !!row.perfil_completo;
        var pct = row.porcentaje_datos !== undefined ? row.porcentaje_datos : (esCompleto ? 100 : 0);
        var faltantes = row.campos_faltantes || [];

        $('#det-completitud-pct').text(pct + '%');
        $('#det-completitud-bar').css('width', pct + '%');
        if (esCompleto) {
            $('#det-completitud-bar').attr('class', 'progress-bar bg-success');
            $('#det-completitud-badge').attr('class', 'badge badge-success px-2 py-1').html('<i class="fas fa-check-circle mr-1"></i>Expediente Completo (100%)');
            $('#det-faltantes-container').hide();
        } else {
            $('#det-completitud-bar').attr('class', 'progress-bar bg-warning');
            $('#det-completitud-badge').attr('class', 'badge badge-warning text-dark font-weight-bold px-2 py-1').html('<i class="fas fa-exclamation-triangle mr-1"></i>Incompleto (' + pct + '%)');
            $('#det-faltantes-container').show();
            var listHtml = '';
            faltantes.forEach(function(item) {
                listHtml += '<li class="text-danger small font-weight-bold"><i class="fas fa-times-circle mr-1 text-danger"></i>' + escaparHtmlSeguro(item) + '</li>';
            });
            $('#det-lista-faltantes').html(listHtml || '<li class="text-muted small">Pendiente de auditar</li>');
        }

        if (row.id) {
            $('#det-btn-expediente').attr('href', '/expedientes/trabajador/' + row.id + '/');
            $('#det-btn-editar').attr('href', '/trabajadores/editar/' + row.id + '/').show();
        }

        window.trabajadorActualModal = row;

        if ($('#det-seccion-acciones').length) {
            var est = (row.estatus || 'activo').toLowerCase().trim();
            $('#det-acciones-badge-actual').text(est.toUpperCase());

            if (est === 'activo') {
                $('#det-bloque-reincorporar').hide();
                $('#det-bloque-cambio-estatus').show();
                $('#det-contenedor-botones-estatus button').show();
            } else {
                $('#det-bloque-reincorporar').show();
                if (est === 'fallecido') {
                    $('#det-bloque-cambio-estatus').hide();
                } else if (est === 'reposo') {
                    $('#det-bloque-cambio-estatus').show();
                    $('#det-contenedor-botones-estatus button').hide();
                    $('#det-contenedor-botones-estatus button[data-acc="incapacitado"]').show();
                    $('#det-contenedor-botones-estatus button[data-acc="egresar"]').show();
                    $('#det-contenedor-botones-estatus button[data-acc="fallecer"]').show();
                } else if (est === 'incapacitado') {
                    $('#det-bloque-cambio-estatus').show();
                    $('#det-contenedor-botones-estatus button').hide();
                    $('#det-contenedor-botones-estatus button[data-acc="jubilar"]').show();
                    $('#det-contenedor-botones-estatus button[data-acc="fallecer"]').show();
                } else if (est === 'suspendido') {
                    $('#det-bloque-cambio-estatus').show();
                    $('#det-contenedor-botones-estatus button').hide();
                    $('#det-contenedor-botones-estatus button[data-acc="egresar"]').show();
                    $('#det-contenedor-botones-estatus button[data-acc="fallecer"]').show();
                } else if (est === 'egresado') {
                    $('#det-bloque-cambio-estatus').show();
                    $('#det-contenedor-botones-estatus button').hide();
                    $('#det-contenedor-botones-estatus button[data-acc="fallecer"]').show();
                } else if (est === 'jubilado') {
                    $('#det-bloque-cambio-estatus').show();
                    $('#det-contenedor-botones-estatus button').hide();
                    $('#det-contenedor-botones-estatus button[data-acc="fallecer"]').show();
                }
            }
        }

        $('#modalDetallesTrabajador').modal('show');
    };

    function fetchJsonResiliente(url, timeoutMs, reintentos) {
        var espera = timeoutMs || 6000;
        var intentosRestantes = (typeof reintentos === 'number') ? reintentos : 1;

        return new Promise(function(resolve, reject) {
            function intentar(quedan) {
                var controller = (typeof AbortController !== 'undefined') ? new AbortController() : null;
                var timer = controller ? setTimeout(function() { controller.abort(); }, espera) : null;

                fetch(url, {
                    credentials: 'same-origin',
                    headers: { 'X-Requested-With': 'XMLHttpRequest' },
                    signal: controller ? controller.signal : undefined
                })
                    .then(function(resp) {
                        if (timer) clearTimeout(timer);
                        if (!resp.ok) throw new Error('HTTP ' + resp.status);
                        return resp.json();
                    })
                    .then(resolve)
                    .catch(function(err) {
                        if (timer) clearTimeout(timer);
                        if (quedan > 0) {
                            setTimeout(function() { intentar(quedan - 1); }, 500);
                        } else {
                            reject(err);
                        }
                    });
            }
            intentar(intentosRestantes);
        });
    }

    function esFilaCompleta(row) {
        return Boolean(row && (row._detalleCargado || row.fecha_nacimiento_str !== undefined));
    }

    window.cargarYAbrirModalDetalles = function(row) {
        if (!row) return;
        window.abrirModalDetalles(row);
        if (esFilaCompleta(row) || !row.id) return;

        $('#det-fecha-nacimiento, #det-edad, #det-telefono, #det-correo, #det-direccion, #det-centro-votacion, #det-grado, #det-codigo, #det-funciones, #det-fecha-ingreso, #det-anos-servicio').text('Cargando...');

        var idSolicitado = String(row.id);
        fetchJsonResiliente('/api/trabajadores/detalle/' + encodeURIComponent(idSolicitado) + '/', 6000, 1)
            .then(function(detalle) {
                if (!detalle || detalle.error) return;
                Object.assign(row, detalle);
                row._detalleCargado = true;
                var mismoTrabajador = window.trabajadorActualModal && String(window.trabajadorActualModal.id) === idSolicitado;
                if ($('#modalDetallesTrabajador').hasClass('show') && mismoTrabajador) {
                    window.abrirModalDetalles(row);
                }
            })
            .catch(function(err) {
                console.warn('No se pudo completar el detalle del trabajador:', err);
                var mismoTrabajador = window.trabajadorActualModal && String(window.trabajadorActualModal.id) === idSolicitado;
                if ($('#modalDetallesTrabajador').hasClass('show') && mismoTrabajador) {
                    $('#det-fecha-nacimiento, #det-edad, #det-telefono, #det-correo, #det-direccion, #det-centro-votacion, #det-grado, #det-codigo, #det-funciones, #det-fecha-ingreso, #det-anos-servicio').text('Sin conexión (reintente)');
                }
            });
    };

    $(document).on('click', '.btn-ver-detalles', function(e) {
        e.preventDefault();
        var id = $(this).data('id');
        var dataSet = window.trabajadores_json || window.egresados_json || window.incapacitados_json || window.jubilados_json || window.fallecidos_json || window.reposos_json || window.suspendidos_json || (typeof trabajadores_json !== 'undefined' ? trabajadores_json : []);

        var found = null;
        for (var i = 0; i < dataSet.length; i++) {
            if (String(dataSet[i].id) === String(id)) {
                found = dataSet[i];
                break;
            }
        }
        if (!found && $.fn && $.fn.DataTable) {
            $('table.dataTable').each(function() {
                if ($.fn.DataTable.isDataTable(this)) {
                    var dt = $(this).DataTable();
                    var rows = dt.rows().data();
                    for (var r = 0; r < rows.length; r++) {
                        if (rows[r] && String(rows[r].id) === String(id)) {
                            found = rows[r];
                            return false;
                        }
                    }
                }
            });
        }
        if (found) {
            window.cargarYAbrirModalDetalles(found);
        } else {
            console.warn("Trabajador no encontrado en el dataset local para ID:", id);
        }
    });

    window.initModoVista = function(table) {
        if (!table) return;

        function aplicarModo(modo) {
            var esSimple = (modo === 'simple');
            var filtro = window._filtroCompletitudActual || 'todos';
            var colExp = window._colExpedienteIdx;

            var huboCambio = false;
            function ponerVisible(columna, visible) {
                if (columna.visible() !== visible) {
                    columna.visible(visible, false);
                    huboCambio = true;
                }
            }

            table.columns().every(function(idx) {
                if (typeof colExp !== 'undefined' && idx === colExp) {

                    var visibleExp = (filtro === 'incompletos');
                    ponerVisible(this, visibleExp);
                } else {

                    var visible = esSimple ? (idx <= 5) : true;
                    ponerVisible(this, visible);
                }
            });

            if (esSimple) {
                $('#btn-vista-simple')
                    .removeClass('btn-light border text-secondary')
                    .addClass('btn-primary text-white font-weight-bold');
                $('#btn-vista-detallada')
                    .removeClass('btn-primary text-white font-weight-bold')
                    .addClass('btn-light border text-secondary');
            } else {
                $('#btn-vista-detallada')
                    .removeClass('btn-light border text-secondary')
                    .addClass('btn-primary text-white font-weight-bold');
                $('#btn-vista-simple')
                    .removeClass('btn-primary text-white font-weight-bold')
                    .addClass('btn-light border text-secondary');
            }

            if (!huboCambio) return;

            table.columns.adjust();
            table.draw(false);
            setTimeout(function() {
                table.columns.adjust();
            }, 80);
        }

        function asegurarDatosCompletos(alTerminar) {
            var filas = table.rows().data();
            if (!filas.length || window._datosCompletosCargados || esFilaCompleta(filas[0])) {
                alTerminar();
                return;
            }
            var estatus = (filas[0].estatus || '').toLowerCase().trim();
            if (!estatus) {
                alTerminar();
                return;
            }
            var $btn = $('#btn-vista-detallada');
            var htmlPrevio = $btn.html();
            $btn.prop('disabled', true).html('<i class="fas fa-spinner fa-spin mr-1"></i> Cargando...');

            fetchJsonResiliente('/api/trabajadores/completo/' + encodeURIComponent(estatus) + '/', 10000, 1)
                .then(function(fullData) {
                    if (!Array.isArray(fullData)) {
                        throw new Error('Formato de respuesta inválido');
                    }
                    window._datosCompletosCargados = true;
                    window.trabajadores_json = fullData;
                    var globals = ['egresados_json', 'incapacitados_json', 'jubilados_json', 'fallecidos_json', 'reposos_json', 'suspendidos_json'];
                    globals.forEach(function(g) {
                        if (Array.isArray(window[g])) window[g] = fullData;
                    });
                    var busquedaActual = table.search();
                    table.clear().rows.add(fullData);
                    if (busquedaActual) table.search(busquedaActual);
                    $btn.prop('disabled', false).html(htmlPrevio);
                    alTerminar();
                })
                .catch(function(err) {
                    console.warn('No se pudo cargar el listado completo:', err);
                    $btn.prop('disabled', false).html(htmlPrevio);
                    var msg = 'No se pudo cargar la Vista Detallada por un corte de red. Intenta nuevamente.';
                    if (typeof window.mostrarAviso === 'function') {
                        window.mostrarAviso('Conexión interrumpida', msg, 'warning');
                    } else if (window.Swal && typeof window.Swal.fire === 'function') {
                        window.Swal.fire({ icon: 'warning', title: 'Conexión interrumpida', text: msg });
                    } else {
                        alert(msg);
                    }
                });
        }

        $('#btn-vista-simple').off('click').on('click', function(e) {
            e.preventDefault();
            aplicarModo('simple');
        });

        $('#btn-vista-detallada').off('click').on('click', function(e) {
            e.preventDefault();
            asegurarDatosCompletos(function() {
                aplicarModo('detallada');
            });
        });

        aplicarModo('simple');
    };

    window.initFiltroCompletitud = function(table, colExpedienteIndex, selector) {
        if (!table) return;
        var sel = selector || '#select-filtro-completitud';

        var colIdx = colExpedienteIndex;
        if (typeof colIdx === 'undefined' || colIdx === null) {
            table.columns().every(function(idx) {
                var colHeader = $(table.column(idx).header()).text().trim().toLowerCase();
                if (colHeader === 'expediente') {
                    colIdx = idx;
                }
            });
        }
        if (typeof colIdx === 'undefined' || colIdx === null) return;

        window._colExpedienteIdx = colIdx;
        window._filtroCompletitudActual = 'todos';

        if (table.column(colIdx).visible()) {
            table.column(colIdx).visible(false, false);
            table.columns.adjust();
        }

        function aplicarFiltro(val) {
            window._filtroCompletitudActual = val;
            if (val === 'incompletos') {

                table.column(colIdx).visible(true, false);
                table.column(colIdx).search('Incompleto');
            } else if (val === 'completos') {

                table.column(colIdx).visible(false, false);
                table.column(colIdx).search('Completo');
            } else {

                table.column(colIdx).visible(false, false);
                table.column(colIdx).search('');
            }
            table.columns.adjust();
            table.draw();
        }

        $(sel).off('change').on('change', function() {
            aplicarFiltro($(this).val());
        });

        var estadoChip = 0;
        $('#chip-filter-completitud').off('click').on('click', function() {
            estadoChip = (estadoChip + 1) % 3;
            var textSpan = $('#chip-filter-text');
            if (estadoChip === 1) {
                $(this).css({'background': '#d4edda', 'color': '#155724', 'border': '1px solid #c3e6cb'});
                textSpan.text('100% Completos');
                aplicarFiltro('completos');
            } else if (estadoChip === 2) {
                $(this).css({'background': '#fff3cd', 'color': '#856404', 'border': '1px solid #ffeeba'});
                textSpan.text('Fuera de Norma');
                aplicarFiltro('incompletos');
            } else {
                $(this).css({'background': '#f8f9fa', 'color': '#6c757d', 'border': '1px solid #dee2e6'});
                textSpan.text('Calidad: Todos');
                aplicarFiltro('todos');
            }
        });
    };

    $(document).off('click', '.js-accion-estatus').on('click', '.js-accion-estatus', function(e) {
        e.preventDefault();
        var btn = $(this);
        var acc = btn.data('acc');
        var row = window.trabajadorActualModal;
        if (!row) return;

        var id = row.id;
        var nombre = ((row.nombres || '') + ' ' + (row.apellidos || '')).trim();

        $('#modalDetallesTrabajador').modal('hide');

        setTimeout(function() {
            if (acc === 'reincorporar') {
                $('#confirm-accion-icon').attr('class', 'fas fa-user-check fa-3x mb-3 text-success');
                $('#confirm-accion-title').text('REINCORPORAR A ACTIVO');
                $('#confirm-accion-mensaje').html('¿Desea reincorporar a <strong>' + escaparHtmlSeguro(nombre) + '</strong> al personal activo institucionalmente?');
                $('#form-confirmar-accion').attr('action', '/reincorporar_trabajador/' + id + '/');
                $('#btn-confirmar-accion-submit').off('click').on('click', function() {
                    $('#form-confirmar-accion')[0].submit();
                });
                $('#modalConfirmarAccionTrabajador').modal('show');
            } else {
                var url = '';
                var title = 'Motivo del Cambio';
                var placeholder = 'Escriba la razón detallada...';

                if (acc === 'egresar') {
                    url = '/egresar_trabajador/' + id + '/';
                    title = 'Motivo del Egreso';
                    placeholder = 'Escriba la razón o justificación del egreso...';
                } else if (acc === 'reposo') {
                    url = '/trabajador/' + id + '/reposar/';
                    title = 'Motivo del Reposo';
                    placeholder = 'Escriba el diagnóstico médico o motivo del reposo...';
                } else if (acc === 'incapacitado') {
                    url = '/trabajador/' + id + '/incapacitar/';
                    title = 'Motivo de la Incapacidad';
                    placeholder = 'Escriba la causa o diagnóstico de la incapacidad...';
                } else if (acc === 'suspender') {
                    url = '/trabajador/' + id + '/suspender/';
                    title = 'Motivo de la Suspensión';
                    placeholder = 'Escriba la justificación o causa de la suspensión...';
                } else if (acc === 'jubilar') {
                    url = '/trabajadores/jubilar/' + id + '/';
                    title = 'Confirmación de Jubilación';
                    placeholder = 'Observaciones o nota de resolución de jubilación (opcional)...';
                } else if (acc === 'fallecer') {
                    url = '/trabajadores/fallecer/' + id + '/';
                    title = 'Registrar Deceso';
                    placeholder = 'Número de acta de defunción u observaciones (opcional)...';
                }

                if (url) {
                    $('#motivoEstatusTitle').text(title);
                    $('#motivoEstatusTrabajador').text(nombre);
                    var form = $('#form-motivo-estatus');
                    form.attr('action', url);
                    form[0].reset();
                    form.find('textarea[name="motivo_egreso"]').attr('placeholder', placeholder);
                    $('#modalMotivoEstatusTrabajador').modal('show');
                }
            }
        }, 320);
    });

    function escaparHtmlSeguro(str) {
        if (str === null || str === undefined) return '';
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
    }
    window.escaparHtmlSeguro = escaparHtmlSeguro;

    function badgeEstatusHtml(est) {
        var e = (est || 'activo').toLowerCase();
        if (e === 'activo') return '<span class="badge badge-success px-2 py-1"><i class="fas fa-check-circle mr-1"></i>Activo</span>';
        if (e === 'egresado') return '<span class="badge badge-secondary px-2 py-1"><i class="fas fa-user-minus mr-1"></i>Egresado</span>';
        if (e === 'reposo') return '<span class="badge badge-dark px-2 py-1" style="background:#374151;"><i class="fas fa-bed mr-1 text-warning"></i>Reposo</span>';
        if (e === 'suspendido') return '<span class="badge badge-danger px-2 py-1"><i class="fas fa-ban mr-1"></i>Suspendido</span>';
        if (e === 'jubilado') return '<span class="badge badge-info px-2 py-1"><i class="fas fa-user-graduate mr-1"></i>Jubilado</span>';
        if (e === 'incapacitado') return '<span class="badge badge-warning text-dark px-2 py-1"><i class="fas fa-wheelchair mr-1"></i>Incapacitado</span>';
        if (e === 'fallecido') return '<span class="badge badge-dark px-2 py-1" style="background:#111827;"><i class="fas fa-skull mr-1 text-danger"></i>Fallecido</span>';
        return '<span class="badge badge-light border px-2 py-1">' + escaparHtmlSeguro((est || '').toUpperCase()) + '</span>';
    }

    var AVATAR_COLORS = ['#2563eb', '#059669', '#d97706', '#dc2626', '#7c3aed', '#0891b2', '#4b5563'];

    window.renderTarjetaTrabajador = function(row) {
        if (!row) return '';
        var nombres = (row.nombres || '').trim();
        var apellidos = (row.apellidos || '').trim();
        var nombreCompleto = (nombres + ' ' + apellidos).trim() || 'Sin Nombre';

        var initials = '';
        if (nombres && apellidos) {
            initials = nombres.charAt(0) + apellidos.charAt(0);
        } else if (nombreCompleto) {
            initials = nombreCompleto.substring(0, 2);
        }
        initials = initials.toUpperCase();

        var charCodeSum = nombreCompleto.split('').reduce(function(acc, char) { return acc + char.charCodeAt(0); }, 0);
        var avatarBg = AVATAR_COLORS[charCodeSum % AVATAR_COLORS.length];

        var est = (row.estatus || 'activo').toLowerCase().trim();
        var motivoFechaHtml = '';
        var fechaEgreso = /\d/.test(row.fecha_egreso_str || '') ? row.fecha_egreso_str : '';
        if (est !== 'activo' && (fechaEgreso || row.motivo_egreso)) {
            motivoFechaHtml = '<div class="card-trabajador-estatus-fecha small text-danger text-truncate mt-1 font-weight-bold"><i class="fas fa-calendar-alt mr-1"></i>' + escaparHtmlSeguro(fechaEgreso) + (fechaEgreso && row.motivo_egreso ? ' &bull; ' : '') + (row.motivo_egreso ? '' + escaparHtmlSeguro(row.motivo_egreso) : '') + '</div>';
        }

        var badgeCompletitud = row.perfil_completo
            ? '<span class="badge badge-pill badge-light text-success border border-success-subtle font-weight-bold py-1 px-2"><i class="fas fa-check-circle mr-1"></i>100% Completo</span>'
            : '<span class="badge badge-pill badge-light text-warning border border-warning-subtle font-weight-bold py-1 px-2"><i class="fas fa-exclamation-triangle mr-1"></i>' + (row.porcentaje_datos || 0) + '% Incompleto</span>';

        return '<div class="tarjeta-trabajador-mobile js-tarjeta-trabajador" data-id="' + row.id + '">' +
            '<div class="card-trabajador-inner">' +
                '<div class="d-flex align-items-center mb-2">' +
                    '<div class="avatar-mobile-circle shadow-sm mr-2 mr-sm-3" style="background-color: ' + avatarBg + ';">' +
                        escaparHtmlSeguro(initials) +
                    '</div>' +
                    '<div class="flex-grow-1 text-truncate">' +
                        '<div class="d-flex align-items-center justify-content-between">' +
                            '<h6 class="mb-0 font-weight-bold text-dark text-truncate pr-1">' + escaparHtmlSeguro(nombreCompleto) + '</h6>' +
                            '<i class="fas fa-chevron-right text-muted small ml-1"></i>' +
                        '</div>' +
                        '<div class="d-flex align-items-center flex-wrap gap-1 mt-1">' +
                            '<span class="badge badge-light border text-dark font-weight-bold py-1 px-2">V-' + escaparHtmlSeguro(row.cedula || '-') + '</span>' +
                            badgeEstatusHtml(row.estatus) +
                        '</div>' +
                    '</div>' +
                '</div>' +
                '<div class="card-trabajador-detalles">' +
                    '<div class="text-truncate text-secondary small mb-1">' +
                        '<i class="fas fa-briefcase text-primary mr-1"></i>' +
                        '<strong class="text-dark">' + escaparHtmlSeguro(row.cargo_nombre || 'Sin cargo') + '</strong>' +
                    '</div>' +
                    '<div class="text-truncate text-muted small mb-1">' +
                        '<i class="fas fa-hospital text-muted mr-1"></i>' +
                        escaparHtmlSeguro(row.dependencia || 'Sin dependencia') +
                        (row.ubicacion_fisica ? ' <span class="text-secondary">(' + escaparHtmlSeguro(row.ubicacion_fisica) + ')</span>' : '') +
                    '</div>' +
                    motivoFechaHtml +
                '</div>' +
                '<div class="card-trabajador-footer border-top pt-2 mt-2 d-flex justify-content-between align-items-center">' +
                    badgeCompletitud +
                    '<span class="text-primary font-weight-bold small d-inline-flex align-items-center">' +
                        '<i class="fas fa-user-cog mr-1"></i>Ver detalles y acciones' +
                    '</span>' +
                '</div>' +
            '</div>' +
        '</div>';
    };

    window.searchTextoTrabajador = function(row) {
        if (!row) return '';
        return [
            row.nombres || '',
            row.apellidos || '',
            row.cedula || '',
            row.cargo_nombre || '',
            row.dependencia || '',
            row.codigo || '',
            row.ubicacion_fisica || '',
            row.estatus || '',
            row.telefono || '',
            row.correo || '',
            row.motivo_egreso || ''
        ].join(' ');
    };

    window.initTablaPersonalMobile = function(options) {
        var tableId = options.tableId;
        var dataSet = options.dataSet || [];
        var emptyText = options.emptyText || 'No hay trabajadores disponibles';

        if ($.fn.DataTable.isDataTable(tableId)) {
            $(tableId).DataTable().destroy();
            $(tableId).empty();
        }

        var barra = document.querySelector('.bottom-nav');
        var altoBarra = barra && barra.offsetHeight ? barra.offsetHeight : 0;
        var tableHeight = Math.max(320, window.innerHeight - $(tableId).offset().top - altoBarra - 12);

        var table = $(tableId).DataTable({
            data: dataSet,
            deferRender: true,
            scroller: {
                loadingIndicator: true,
                displayBuffer: 4,
                boundaryScale: 0.5
            },
            scrollY: tableHeight + 'px',

            scrollCollapse: false,
            paging: true,
            serverSide: false,
            info: true,
            searching: true,
            ordering: false,
            autoWidth: false,
            dom: 't',
            language: {
                emptyTable: emptyText,
                info: 'Mostrando _START_ al _END_ de _TOTAL_ registros',
                zeroRecords: 'No se encontraron resultados'
            },
            columns: [
                {
                    data: null,
                    render: function(row, type) {
                        if (type === 'display') {
                            return window.renderTarjetaTrabajador(row);
                        }
                        return window.searchTextoTrabajador(row);
                    }
                },
                {
                    data: 'perfil_completo',
                    visible: false,
                    render: function(data) {
                        return data ? 'Completo' : 'Incompleto';
                    }
                }
            ]
        });

        if (window.initFiltroCompletitud) {
            window.initFiltroCompletitud(table, 1);
        }

        $('#btn-toggle-search-native').off('click').on('click', function() {
            $('#buscador-cedula').slideToggle('fast', function() {
                if ($(this).is(':visible')) $('#input-buscar-cedula').focus();
            });
        });

        var debounceBusquedaTimer = null;
        $('#input-buscar-cedula').off('input.asicMobileSearch keyup.asicMobileSearch keyup').on('input.asicMobileSearch', function() {
            var valor = this.value;
            clearTimeout(debounceBusquedaTimer);
            debounceBusquedaTimer = setTimeout(function() {
                table.search(valor).draw();
            }, 180);
        }).on('keyup.asicMobileSearch', function(e) {
            if (e.key === 'Enter') {
                clearTimeout(debounceBusquedaTimer);
                table.search(this.value).draw();
            }
        });
        window._cancelarDebounceBusquedaMobile = function() {
            clearTimeout(debounceBusquedaTimer);
        };

        setTimeout(function() {
            $('#tabla-container').css('opacity', '1');
            table.columns.adjust();
        }, 150);

        return table;
    };

    window.cerrarBuscadorTabla = function() {
        if (typeof window._cancelarDebounceBusquedaMobile === 'function') {
            window._cancelarDebounceBusquedaMobile();
        }
        var $input = $('#input-buscar-cedula');
        $input.val('');
        if (window.table && typeof window.table.search === 'function') {
            window.table.search('').draw();
        } else {
            $('table.dataTable, #tabla-trabajadores, #tabla-fallecidos, #tabla-jubilados, #tabla-reposos, #tabla-egresados, #tabla-incapacitados, #tabla-suspendidos').each(function() {
                if ($.fn.DataTable && $.fn.DataTable.isDataTable(this)) {
                    $(this).DataTable().search('').draw();
                }
            });
        }
        $('#buscador-cedula').slideUp(200);
    };

    $(document).off('click', '#btn-cerrar-buscador, .btn-cerrar-buscador').on('click', '#btn-cerrar-buscador, .btn-cerrar-buscador', function(e) {
        e.preventDefault();
        window.cerrarBuscadorTabla();
    });

    $(document).off('keydown', '#input-buscar-cedula').on('keydown', '#input-buscar-cedula', function(e) {
        if (e.key === 'Escape') {
            e.preventDefault();
            window.cerrarBuscadorTabla();
        }
    });

    $(document).off('click', '.js-tarjeta-trabajador').on('click', '.js-tarjeta-trabajador', function(e) {
        if ($(e.target).closest('a, button, input, label').length > 0) return;
        var id = $(this).data('id');
        var dataSet = window.trabajadores_json || window.egresados_json || window.incapacitados_json || window.jubilados_json || window.fallecidos_json || window.reposos_json || window.suspendidos_json || (typeof trabajadores_json !== 'undefined' ? trabajadores_json : []);
        var found = null;
        for (var i = 0; i < dataSet.length; i++) {
            if (String(dataSet[i].id) === String(id)) {
                found = dataSet[i];
                break;
            }
        }
        if (found) {
            window.cargarYAbrirModalDetalles(found);
        }
    });

})();

  const _rawDir = JSON.parse(document.getElementById("directorio-trabajadores-raw").textContent);
  window.directorioTrabajadores = typeof _rawDir === "string" ? JSON.parse(_rawDir) : _rawDir;

(function () {
    var dtDirectorio = null;
    var filtroSoloConCorreo = false;

    function safeVal(val) {
        return escaparHtml(val);
    }

    function inicializarDataTableScroller() {
        var dataSet = window.directorioTrabajadores || [];

        $.fn.dataTable.ext.search.push(function(settings, data, dataIndex) {
            if (!settings || !settings.nTable || settings.nTable.id !== 'tablaDirectorioTrabajadores') {
                return true;
            }
            var termino = ($('#inputBuscarDirectorio').val() || '').trim();
            if (termino.length < 1) {
                return false;
            }
            if (filtroSoloConCorreo) {
                var row = dataSet[dataIndex];
                if (!row) return false;
                var correo = row.correo || '';
                return correo.indexOf('@') !== -1;
            }
            return true;
        });

        if ($.fn.DataTable.isDataTable('#tablaDirectorioTrabajadores')) {
            $('#tablaDirectorioTrabajadores').DataTable().destroy();
        }

        dtDirectorio = $('#tablaDirectorioTrabajadores').DataTable({
            data: dataSet,
            deferRender: true,
            scrollY: '340px',
            scrollCollapse: true,
            scroller: {
                loadingIndicator: true,
                displayBuffer: 4,
                boundaryScale: 0.5
            },
            dom: 'ti',
            ordering: true,
            order: [[2, 'asc']],
            autoWidth: false,
            language: {
                zeroRecords: '<div class="text-center py-4 text-muted"><p class="font-weight-bold mb-0">Escriba para buscar.</p></div>',
                info: 'Mostrando del _START_ al _END_ de _TOTAL_ trabajadores',
                infoFiltered: '(filtrado de _MAX_ trabajadores en total)',
                infoEmpty: '0 trabajadores'
            },
            drawCallback: function(settings) {
                var termino = ($('#inputBuscarDirectorio').val() || '').trim();
                var $emptyTd = $('#tablaDirectorioTrabajadores tbody td.dataTables_empty');
                if ($emptyTd.length) {
                    if (termino.length < 1) {
                        $emptyTd.html(
                            '<div class="text-center py-5 text-muted">' +
                            '  <div class="mb-3"><span class="p-3 d-inline-block rounded-circle" style="background: rgba(37,99,235,0.08);"><i class="fas fa-search fa-2x text-primary"></i></span></div>' +
                            '  <h6 class="font-weight-bold text-dark mb-1">Directorio de Personal</h6>' +
                            '  <p class="small text-muted mb-0">Escriba una Cédula, Nombre, Apellido o Cargo en el buscador para consultar trabajadores.</p>' +
                            '</div>'
                        );
                    } else {
                        var terminoEsc = $('<div>').text(termino).html();
                        $emptyTd.html(
                            '<div class="text-center py-5 text-muted">' +
                            '  <div class="mb-3"><span class="p-3 d-inline-block rounded-circle" style="background: rgba(239,68,68,0.08);"><i class="fas fa-search-minus fa-2x text-danger"></i></span></div>' +
                            '  <h6 class="font-weight-bold text-dark mb-1">Sin coincidencias</h6>' +
                            '  <p class="small text-muted mb-0">No se encontraron trabajadores que coincidan con <strong>"' + terminoEsc + '"</strong>.</p>' +
                            '</div>'
                        );
                    }
                }
            },
            infoCallback: function(settings, start, end, max, total, pre) {
                var termino = ($('#inputBuscarDirectorio').val() || '').trim();
                if (termino.length < 1) {
                    return '<i class="fas fa-info-circle text-primary mr-1"></i> Escriba en el buscador para consultar entre los ' + max.toLocaleString() + ' trabajadores registrados.';
                }
                if (total === 0) {
                    return '<i class="fas fa-exclamation-circle text-secondary mr-1"></i> 0 trabajadores encontrados';
                }
                return '<i class="fas fa-check-circle text-success mr-1"></i> Mostrando ' + start + ' al ' + end + ' de ' + total + ' coincidencia' + (total === 1 ? '' : 's');
            },
            columns: [
                {
                    data: null,
                    width: '6%',
                    className: 'text-center align-middle font-weight-bold text-muted small',
                    render: function(data, type, row, meta) {
                        return meta.row + 1;
                    }
                },
                {
                    data: 'cedula',
                    width: '16%',
                    className: 'align-middle',
                    render: function(data) {
                        return '<span class="font-weight-bold text-dark"><i class="fas fa-id-card text-muted mr-1"></i>' + safeVal(data) + '</span>';
                    }
                },
                {
                    data: 'nombre',
                    width: '32%',
                    className: 'align-middle',
                    render: function(data) {
                        return '<span class="font-weight-bold text-primary">' + safeVal(data) + '</span>';
                    }
                },
                {
                    data: 'cargo',
                    width: '20%',
                    className: 'align-middle small',
                    render: function(data, type, row) {
                        var crg = safeVal(data) || 'Personal';
                        var dep = row.dependencia ? ('<br><span class="text-muted"><i class="fas fa-hospital-alt mr-1"></i>' + safeVal(row.dependencia) + '</span>') : '';
                        return '<strong>' + crg + '</strong>' + dep;
                    }
                },
                {
                    data: 'correo',
                    width: '16%',
                    className: 'align-middle',
                    render: function(data) {
                        if (data && data.indexOf('@') !== -1) {
                            return '<span class="badge badge-primary px-2 py-1"><i class="far fa-envelope mr-1"></i>' + safeVal(data) + '</span>';
                        }
                        return '<span class="badge badge-light border text-muted px-2 py-1"><i class="fas fa-exclamation-circle mr-1"></i>Sin correo</span>';
                    }
                },
                {
                    data: null,
                    width: '10%',
                    orderable: false,
                    className: 'text-center align-middle',
                    render: function(data, type, row) {
                        var tieneCorreo = row.correo && row.correo.indexOf('@') !== -1;
                        var btnCls = tieneCorreo ? 'btn-success' : 'btn-outline-secondary';
                        return '<button type="button" class="btn btn-sm ' + btnCls + ' rounded-pill px-3 font-weight-bold btn-seleccionar-fila shadow-sm" ' +
                               'data-id="' + row.id + '" ' +
                               'data-nombre="' + encodeURIComponent(row.nombre) + '" ' +
                               'data-cedula="' + escaparHtml(row.cedula) + '" ' +
                               'data-cargo="' + encodeURIComponent(row.cargo) + '" ' +
                               'data-dep="' + encodeURIComponent(row.dependencia || '') + '" ' +
                               'data-correo="' + escaparHtml(row.correo || '') + '" ' +
                               'title="Seleccionar este trabajador">' +
                               '<i class="fas fa-check mr-1"></i> Elegir</button>';
                    }
                }
            ]
        });

        var timerBusqueda = null;
        function ejecutarBusqueda() {
            var termino = ($('#inputBuscarDirectorio').val() || '').trim();
            if (termino.length > 0) {
                $('#btnLimpiarBusqueda').show();
            } else {
                $('#btnLimpiarBusqueda').hide();
            }
            if (dtDirectorio) {
                dtDirectorio.search(termino).draw();
                if (dtDirectorio.scroller) {
                    dtDirectorio.scroller.measure(false);
                }
            }
        }

        $('#btnEjecutarBusqueda').on('click', function(e) {
            e.preventDefault();
            ejecutarBusqueda();
        });

        $('#btnLimpiarBusqueda').on('click', function(e) {
            e.preventDefault();
            $('#inputBuscarDirectorio').val('').focus();
            ejecutarBusqueda();
        });

        $('#inputBuscarDirectorio').on('input keyup', function(e) {
            clearTimeout(timerBusqueda);
            if (e.key === 'Enter') {
                ejecutarBusqueda();
            } else {
                timerBusqueda = setTimeout(ejecutarBusqueda, 180);
            }
        });

        $('#lblFiltroTodos').on('click', function() {
            filtroSoloConCorreo = false;
            if (dtDirectorio) dtDirectorio.draw();
        });

        $('#lblFiltroConCorreo').on('click', function() {
            filtroSoloConCorreo = true;
            if (dtDirectorio) dtDirectorio.draw();
        });

        $('#modalDirectorioTrabajadores').on('show.bs.modal', function () {
            $('#inputBuscarDirectorio').val('');
            $('#btnLimpiarBusqueda').hide();
            if (dtDirectorio) {
                dtDirectorio.search('').draw();
            }
        });

        $('#modalDirectorioTrabajadores').on('shown.bs.modal', function () {
            if (dtDirectorio) {
                dtDirectorio.columns.adjust();
                if (dtDirectorio.scroller) {
                    dtDirectorio.scroller.measure(false);
                }
            }
            $('#inputBuscarDirectorio').focus();
        });

        $('#tablaDirectorioTrabajadores').on('click', '.btn-seleccionar-fila', function(e) {
            e.preventDefault();
            var id = $(this).data('id');
            var nombre = decodeURIComponent($(this).data('nombre'));
            var cedula = $(this).data('cedula');
            var cargo = decodeURIComponent($(this).data('cargo'));
            var dep = decodeURIComponent($(this).data('dep'));
            var correo = ($(this).data('correo') || '').trim();

            $('#input_trabajador_id').val(id);
            $('#txtTrabajadorNombre').text(nombre);
            $('#txtTrabajadorCedula').text(cedula);
            $('#txtTrabajadorCargo').text(cargo);
            $('#txtTrabajadorDep').text(dep);
            if (dep) {
                $('#wrapTrabajadorDep').show();
            } else {
                $('#wrapTrabajadorDep').hide();
            }
            $('#avatarLetras').text((nombre || 'CI').substring(0, 2).toUpperCase());
            $('#cardTrabajadorSeleccionado').slideDown(200);

            $('#modalDirectorioTrabajadores').modal('hide');

            if (correo && correo.indexOf('@') !== -1) {
                $('#id_destinatario').val(correo);
            } else {

                $('#id_destinatario').val('').focus();
                var avisoSinCorreo = 'El trabajador seleccionado no tiene correo registrado. Escriba una dirección manualmente.';
                if (typeof window.showToast === 'function') {
                    window.showToast('warning', 'Sin correo registrado', avisoSinCorreo, 4000);
                } else if (typeof window.asicAlert === 'function') {
                    window.asicAlert(avisoSinCorreo);
                }
            }
        });
    }

    $('#btnQuitarTrabajador').on('click', function () {
        $('#input_trabajador_id').val('');
        $('#cardTrabajadorSeleccionado').slideUp(200);
    });

    var MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
    var $inputArchivo = $('#id_archivo');
    var $previewCont = $('#filePreviewContainer');
    var $nameTxt = $('#fileNameTxt');
    var $sizeTxt = $('#fileSizeTxt');

    $inputArchivo.on('change', function () {
        $('#id_documento_precargado').val('');
        $('#id_expediente_precargado').val('');
        if (this.files && this.files[0]) {
            var file = this.files[0];
            if (file.size > MAX_UPLOAD_BYTES) {
                this.value = '';
                $previewCont.hide();
                var msgPeso = 'El archivo seleccionado supera el límite permitido de 10 MB.';
                if (typeof window.showToast === 'function') {
                    window.showToast('error', 'Archivo demasiado pesado', msgPeso, 4000);
                } else if (typeof window.asicAlert === 'function') {
                    window.asicAlert(msgPeso);
                }
                return;
            }
            var sizeKb = Math.round(file.size / 1024);
            var sizeStr = sizeKb > 1024 ? (sizeKb / 1024).toFixed(2) + ' MB' : sizeKb + ' KB';

            $nameTxt.text(file.name);
            $sizeTxt.text(sizeStr);
            $previewCont.fadeIn(200);
        } else {
            $previewCont.hide();
        }
    });

    window.quitarArchivo = function () {
        $inputArchivo.val('');
        $('#id_documento_precargado').val('');
        $('#id_expediente_precargado').val('');
        $previewCont.fadeOut(150);
    };

    window.limpiarFormulario = function () {
        $('#id_destinatario').val('');
        $('#id_asunto').val('');
        $('#id_mensaje').val('');
        $('#input_trabajador_id').val('');
        $('#cardTrabajadorSeleccionado').slideUp(200);
        quitarArchivo();
    };

    $('#formRedactarCorreo').on('submit', function () {
        var dest = $('#id_destinatario').val().trim();
        var asu = $('#id_asunto').val().trim();
        var men = $('#id_mensaje').val().trim();

        if (!dest || !asu || !men) {
            return true;
        }

        var $btn = $('#btnEnviarCorreo');
        $btn.prop('disabled', true).html(
            '<span class="spinner-border spinner-border-sm mr-2" role="status" aria-hidden="true"></span> Transmitiendo correo vía SMTP...'
        );
    });

    $(document).ready(function () {
        inicializarDataTableScroller();
    });

})();

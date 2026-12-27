  const _rawDirMob = JSON.parse(document.getElementById("directorio-trabajadores-raw-mob").textContent);
  window.directorioTrabajadores = typeof _rawDirMob === "string" ? JSON.parse(_rawDirMob) : _rawDirMob;

(function () {
    var dtDirectorioMob = null;
    var filtroSoloConCorreo = false;

    function safeVal(val) {
        return escaparHtml(val);
    }

    function initDirectorioMobile() {
        var dataSet = window.directorioTrabajadores || [];

        $.fn.dataTable.ext.search.push(function(settings, data, dataIndex) {
            if (!settings || !settings.nTable || settings.nTable.id !== 'tablaDirectorioMob') {
                return true;
            }
            var termino = ($('#buscadorDirectorioMob').val() || '').trim();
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

        if ($.fn.DataTable.isDataTable('#tablaDirectorioMob')) {
            $('#tablaDirectorioMob').DataTable().destroy();
        }

        dtDirectorioMob = $('#tablaDirectorioMob').DataTable({
            data: dataSet,
            deferRender: true,
            scrollY: '320px',
            scrollCollapse: true,
            scroller: {
                loadingIndicator: true,
                displayBuffer: 4,
                boundaryScale: 0.5
            },
            dom: 'ti',
            ordering: true,
            order: [[1, 'asc']],
            autoWidth: false,
            language: {
                zeroRecords: '<div class="text-center py-3 text-muted"><p class="small font-weight-bold mb-0">Escriba para buscar.</p></div>',
                info: '_START_ - _END_ de _TOTAL_',
                infoFiltered: '(de _MAX_)',
                infoEmpty: '0 registros'
            },
            drawCallback: function(settings) {
                var termino = ($('#buscadorDirectorioMob').val() || '').trim();
                var $emptyTd = $('#tablaDirectorioMob tbody td.dataTables_empty');
                if ($emptyTd.length) {
                    if (termino.length < 1) {
                        $emptyTd.html(
                            '<div class="text-center py-4 text-muted">' +
                            '  <i class="fas fa-search fa-2x text-primary mb-2 opacity-50"></i>' +
                            '  <p class="small font-weight-bold text-dark mb-1">Directorio de Personal</p>' +
                            '  <p class="small text-muted mb-0">Escriba cédula, nombre o cargo para buscar.</p>' +
                            '</div>'
                        );
                    } else {
                        var terminoEsc = $('<div>').text(termino).html();
                        $emptyTd.html(
                            '<div class="text-center py-4 text-muted">' +
                            '  <i class="fas fa-search-minus fa-2x text-danger mb-2 opacity-50"></i>' +
                            '  <p class="small font-weight-bold text-dark mb-1">Sin coincidencias</p>' +
                            '  <p class="small text-muted mb-0">No se encontraron resultados para "' + terminoEsc + '".</p>' +
                            '</div>'
                        );
                    }
                }
            },
            infoCallback: function(settings, start, end, max, total, pre) {
                var termino = ($('#buscadorDirectorioMob').val() || '').trim();
                if (termino.length < 1) {
                    return 'Escriba para buscar (' + max + ' disp.)';
                }
                return total === 0 ? '0 resultados' : start + ' - ' + end + ' de ' + total;
            },
            columns: [
                {
                    data: 'cedula',
                    width: '30%',
                    className: 'align-middle small font-weight-bold',
                    render: function(data) {
                        return '<i class="fas fa-id-card text-muted mr-1"></i>' + safeVal(data);
                    }
                },
                {
                    data: 'nombre',
                    width: '50%',
                    className: 'align-middle small',
                    render: function(data, type, row) {
                        var crg = safeVal(row.cargo) || 'Personal';
                        var correo = row.correo && row.correo.indexOf('@') !== -1 ?
                            ('<span class="text-primary d-block font-weight-bold"><i class="far fa-envelope mr-1"></i>' + safeVal(row.correo) + '</span>') :
                            '<span class="text-muted d-block small">Sin correo</span>';
                        return '<strong>' + safeVal(data) + '</strong><br><small class="text-secondary">' + crg + '</small>' + correo;
                    }
                },
                {
                    data: null,
                    width: '20%',
                    orderable: false,
                    className: 'text-center align-middle',
                    render: function(data, type, row) {
                        var tieneCorreo = row.correo && row.correo.indexOf('@') !== -1;
                        var btnCls = tieneCorreo ? 'btn-success' : 'btn-outline-secondary';
                        return '<button type="button" class="btn btn-xs ' + btnCls + ' rounded-pill px-2 py-1 font-weight-bold btn-seleccionar-mob" ' +
                               'data-id="' + row.id + '" ' +
                               'data-nombre="' + encodeURIComponent(row.nombre) + '" ' +
                               'data-cedula="' + escaparHtml(row.cedula) + '" ' +
                               'data-cargo="' + encodeURIComponent(row.cargo) + '" ' +
                               'data-correo="' + escaparHtml(row.correo || '') + '" ' +
                               'style="font-size: 0.75rem;">Elegir</button>';
                    }
                }
            ]
        });

        var timerBusquedaMob = null;
        function ejecutarBusquedaMob() {
            var termino = ($('#buscadorDirectorioMob').val() || '').trim();
            if (termino.length > 0) {
                $('#btnLimpiarMob').show();
            } else {
                $('#btnLimpiarMob').hide();
            }
            if (dtDirectorioMob) {
                dtDirectorioMob.search(termino).draw();
                if (dtDirectorioMob.scroller) {
                    dtDirectorioMob.scroller.measure(false);
                }
            }
        }

        $('#btnBuscarMob').on('click', function(e) {
            e.preventDefault();
            ejecutarBusquedaMob();
        });

        $('#btnLimpiarMob').on('click', function(e) {
            e.preventDefault();
            $('#buscadorDirectorioMob').val('').focus();
            ejecutarBusquedaMob();
        });

        $('#buscadorDirectorioMob').on('input keyup', function(e) {
            clearTimeout(timerBusquedaMob);
            if (e.key === 'Enter') {
                ejecutarBusquedaMob();
            } else {
                timerBusquedaMob = setTimeout(ejecutarBusquedaMob, 180);
            }
        });

        $('#btnFiltroMobTodos').on('click', function() {
            $('.btn-filtro-mob').removeClass('active');
            $(this).addClass('active');
            filtroSoloConCorreo = false;
            if (dtDirectorioMob) dtDirectorioMob.draw();
        });

        $('#btnFiltroMobConCorreo').on('click', function() {
            $('.btn-filtro-mob').removeClass('active');
            $(this).addClass('active');
            filtroSoloConCorreo = true;
            if (dtDirectorioMob) dtDirectorioMob.draw();
        });

        $('#modalDirectorioTrabajadores').on('show.bs.modal', function () {
            $('#buscadorDirectorioMob').val('');
            $('#btnLimpiarMob').hide();
            if (dtDirectorioMob) {
                dtDirectorioMob.search('').draw();
            }
        });

        $('#modalDirectorioTrabajadores').on('shown.bs.modal', function () {
            if (dtDirectorioMob) {
                dtDirectorioMob.columns.adjust();
                if (dtDirectorioMob.scroller) {
                    dtDirectorioMob.scroller.measure(false);
                }
            }
            $('#buscadorDirectorioMob').focus();
        });

        $('#tablaDirectorioMob').on('click', '.btn-seleccionar-mob', function (e) {
            e.preventDefault();
            var id = $(this).data('id');
            var nombre = decodeURIComponent($(this).data('nombre'));
            var cedula = $(this).data('cedula');
            var cargo = decodeURIComponent($(this).data('cargo'));
            var correo = ($(this).data('correo') || '').trim();

            $('#input_trabajador_id').val(id);
            $('#txtTrabajadorNombre').text(nombre);
            $('#txtTrabajadorCedula').text(cedula);
            $('#txtTrabajadorCargo').text(cargo);
            $('#avatarLetras').text((nombre || 'CI').substring(0, 2).toUpperCase());
            $('#cardTrabajadorSeleccionado').slideDown(150);

            $('#modalDirectorioTrabajadores').modal('hide');

            if (correo && correo.indexOf('@') !== -1) {
                $('#id_destinatario').val(correo);
            } else {

                $('#id_destinatario').val('').focus();
                var avisoSinCorreo = 'Este trabajador no tiene correo registrado. Ingrese una dirección manualmente.';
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
        $('#cardTrabajadorSeleccionado').slideUp(150);
    });

    var MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
    var $inputArchivo = $('#id_archivo');
    var $previewContMob = $('#filePreviewContainerMob');
    var $nameTxtMob = $('#fileNameTxtMob');
    var $sizeTxtMob = $('#fileSizeTxtMob');

    $inputArchivo.on('change', function () {
        $('#id_documento_precargado_mob').val('');
        $('#id_expediente_precargado_mob').val('');
        if (this.files && this.files[0]) {
            var file = this.files[0];
            if (file.size > MAX_UPLOAD_BYTES) {
                this.value = '';
                $previewContMob.hide();
                $('#lblAdjunto').text('Tocar para adjuntar archivo');
                var msgPeso = 'El archivo supera el límite permitido de 10 MB.';
                if (typeof window.showToast === 'function') {
                    window.showToast('error', 'Archivo muy pesado', msgPeso, 4000);
                } else if (typeof window.asicAlert === 'function') {
                    window.asicAlert(msgPeso);
                }
                return;
            }
            var sizeKb = Math.round(file.size / 1024);
            var sizeStr = sizeKb > 1024 ? (sizeKb / 1024).toFixed(2) + ' MB' : sizeKb + ' KB';

            $nameTxtMob.text(file.name);
            $sizeTxtMob.text('(' + sizeStr + ')');
            $previewContMob.fadeIn(150);
            $('#lblAdjunto').text('Archivo seleccionado:');
        } else {
            $previewContMob.hide();
            $('#lblAdjunto').text('Tocar para adjuntar archivo');
        }
    });

    window.quitarArchivoMob = function () {
        $inputArchivo.val('');
        $('#id_documento_precargado_mob').val('');
        $('#id_expediente_precargado_mob').val('');
        $previewContMob.fadeOut(150);
        $('#lblAdjunto').text('Tocar para adjuntar archivo');
    };

    $('#formRedactarCorreoMob').on('submit', function () {
        var dest = $('#id_destinatario').val().trim();
        var asu = $('#id_asunto').val().trim();
        var men = $('#id_mensaje').val().trim();

        if (!dest || !asu || !men) {
            return true;
        }

        var $btn = $('#btnEnviarCorreoMob');
        $btn.prop('disabled', true).html(
            '<span class="spinner-border spinner-border-sm mr-2" role="status"></span> Enviando...'
        );
    });

    $(document).ready(function () {
        initDirectorioMobile();
    });

})();

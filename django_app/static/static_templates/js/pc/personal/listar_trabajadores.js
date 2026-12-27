(function() {

    var $ = window.jqMaestro || window.jQuery || window.$;
    var table;

    window.scrollCarousel = function(id, dir) {
        var wrap = document.querySelector(`[data-carousel-id="${id}"] .buttons-carousel-wrapper`);
        if (wrap) wrap.scrollLeft += (dir === 'left' ? -200 : 200);
    };
    function truncate(str, n) { return escaparHtml((str && str.length > n) ? str.substr(0, n - 1) + '...' : (str || '-')); }
    function safe(val) { return val ? escaparHtml(val) : '-'; }

    function initActivos() {

        if (!$.fn.DataTable) {
            console.warn("Esperando a DataTables...");
            setTimeout(initActivos, 200);
            return;
        }

        console.log("Renderizando Tabla Activos (Scroller Activado)...");

        if ($.fn.DataTable.isDataTable('#tabla-trabajadores')) {
            $('#tabla-trabajadores').DataTable().destroy();
            $('#tabla-trabajadores').empty();
        }

        var dataSet = (window.trabajadores_json) ? window.trabajadores_json : [];

        table = $('#tabla-trabajadores').DataTable({
            data: dataSet,

            deferRender: true,
            scroller: {
                loadingIndicator: true,
                displayBuffer: 4,
                boundaryScale: 0.5
            },
            scrollY: '55vh',
            scrollX: true,
            scrollCollapse: true,

            paging: true,
            serverSide: false,
            info: true,
            searching: true,
            dom: 't',
            ordering: false,

            language: {
                "emptyTable": "No hay trabajadores activos registrados",
                "info": "Mostrando _START_ al _END_ de _TOTAL_ trabajadores",
                "zeroRecords": "No se encontraron resultados"
            },

            columnDefs: [{ targets: [0, 1, 2, 3, 4, 5], visible: true }, { targets: '_all', visible: false, defaultContent: '-' }],
            columns: [
                {
                    data: null, className: 'acciones-td',
                    render: function(data, type, row) {
                        return `
                            <button class="btn btn-info btn-sm rounded-circle btn-ver-detalles mr-1" data-id="${row.id}" title="Ver Detalles"><i class="fas fa-eye"></i></button>
                            <a href="/trabajadores/editar/${row.id}/" class="btn btn-primary btn-sm rounded-circle edit-btn" title="Editar"><i class="fas fa-pen"></i></a>
                            <button class="btn btn-warning btn-sm rounded-circle egresar-btn action-confirm-btn" data-id="${row.id}" data-nom="${escaparHtml(row.nombres)}" data-acc="egresar" data-tipo="Egresado" data-icon="fas fa-archive" data-col="text-warning" title="Egresar trabajador"><i class="fas fa-archive"></i></button>
                            <button class="btn btn-danger btn-sm rounded-circle suspender-btn action-confirm-btn" data-id="${row.id}" data-nom="${escaparHtml(row.nombres)}" data-acc="suspender" data-tipo="Suspendido" data-icon="fas fa-ban" data-col="text-danger" title="Suspender trabajador"><i class="fas fa-ban"></i></button>
                            <button class="btn btn-dark btn-sm rounded-circle reposar-btn action-confirm-btn" data-id="${row.id}" data-nom="${escaparHtml(row.nombres)}" data-acc="reposo" data-tipo="En Reposo" data-icon="fas fa-bed" data-col="text-dark" title="Registrar reposo médico"><i class="fas fa-bed"></i></button>
                            <button class="btn btn-secondary btn-sm rounded-circle incapacitar-btn action-confirm-btn" data-id="${row.id}" data-nom="${escaparHtml(row.nombres)}" data-acc="incapacitado" data-tipo="Incapacitado" data-icon="fas fa-wheelchair" data-col="text-secondary" title="Registrar incapacidad médica"><i class="fas fa-wheelchair"></i></button>
                            <button class="btn btn-dark btn-sm rounded-circle fallecer-btn action-confirm-btn" data-id="${row.id}" data-nom="${escaparHtml(row.nombres)}" data-acc="fallecer" data-tipo="Fallecido" data-icon="fas fa-skull-crossbones" data-col="text-dark" title="Registrar fallecimiento"><i class="fas fa-skull-crossbones"></i></button>
                            <button class="btn btn-info btn-sm rounded-circle jubilar-btn action-confirm-btn" data-id="${row.id}" data-nom="${escaparHtml(row.nombres)}" data-acc="jubilar" data-tipo="Jubilado" data-icon="fas fa-user-check" data-col="text-info" title="Procesar jubilación"><i class="fas fa-user-check"></i></button>
                        `;
                    }
                },
                { data: null, className: 'text-center font-weight-bold', render: function (data, type, row, meta) { return meta.row + 1; } },
                { data: 'cedula', className: 'text-center', render: safe },
                { data: 'nombres', className: 'font-weight-bold', render: safe },
                { data: 'apellidos', className: 'font-weight-bold', render: safe },
                { data: 'cargo_nombre', render: function(data) { return `<span title="${escaparHtml(data||'')}">${truncate(data, 25)}</span>`; } },
                { data: 'sexo_display', className: 'text-center', render: safe },
                { data: 'fecha_nacimiento_str', className: 'text-center', render: safe },
                { data: 'edad', className: 'text-center' },
                { data: 'telefono', render: safe },
                { data: 'correo', render: safe },
                { data: 'direccion', render: function(data) { return `<span title="${escaparHtml(data||'')}">${truncate(data, 20)}</span>`; } },
                { data: 'centro_votacion', render: function(data) { return `<span title="${escaparHtml(data||'')}">${truncate(data, 20)}</span>`; } },
                { data: 'grado_instruccion_nombre', render: safe },
                { data: 'tipo_personal', render: function(data) { return data ? data.charAt(0).toUpperCase() + data.slice(1) : '-'; } },
                { data: 'codigo', render: safe },
                { data: 'funciones_descripcion', render: function(data) { return `<span title="${escaparHtml(data||'')}">${truncate(data, 25)}</span>`; } },
                { data: 'dependencia', render: safe },
                { data: 'ubicacion_fisica', render: safe },
                { data: 'fecha_ingreso_str', className: 'text-center', render: safe },
                { data: 'años_servicio', className: 'text-center' },
                { data: 'estatus', className: 'text-center', render: function(data) { return `<span class="badge badge-success px-2">${data ? data.toUpperCase() : ''}</span>`; } },
                {
                    data: 'perfil_completo',
                    className: 'text-center',
                    visible: false,
                    render: function(data, type, row) {
                        var pct = row.porcentaje_datos || 0;
                        var faltantes = (row.campos_faltantes && row.campos_faltantes.length > 0) ? row.campos_faltantes.join(', ') : 'Ninguno';
                        if (data) {
                            return `<span class="badge badge-success px-2 py-1 shadow-sm" title="Expediente 100% Completo"><i class="fas fa-check-circle mr-1"></i>100% Completo</span>`;
                        } else {
                            return `<span class="badge badge-warning text-dark font-weight-bold px-2 py-1 shadow-sm" style="cursor:help;" title="Faltan: ${escaparHtml(faltantes)}" data-toggle="tooltip"><i class="fas fa-exclamation-triangle mr-1"></i>${pct}% Incompleto</span>`;
                        }
                    }
                },
                { data: 'serial_carnet', render: safe },
                { data: 'codigo_carnet', render: safe }
            ]
        });

        if (window.initFiltroCompletitud) {
            window.initFiltroCompletitud(table, 22);
        }

        if (window.initModoVista) {
            window.initModoVista(table);
        }

        requestAnimationFrame(function() {
            table.columns.adjust();
            setTimeout(function() { table.columns.adjust(); }, 120);
        });
        var resizeTimer;
        $(window).off('resize.asicTablaActivos').on('resize.asicTablaActivos', function() {
            clearTimeout(resizeTimer);
            resizeTimer = setTimeout(function() { table.columns.adjust(); }, 120);
        });

        var wrapper = $('#tabla-trabajadores_wrapper');
        var modes = {
            'toggle-edit-mode': 'mode-edit', 'toggle-egresar-mode': 'mode-egresar',
            'toggle-suspender-mode': 'mode-suspender', 'toggle-reposo-mode': 'mode-reposo',
            'toggle-incapacitar-mode': 'mode-incapacitar', 'toggle-fallecer-mode': 'mode-fallecer',
            'toggle-jubilar-mode': 'mode-jubilar'
        };

        Object.keys(modes).forEach(function(btnId) {
            var btn = document.getElementById(btnId);
            if(btn){
                var newBtn = btn.cloneNode(true);
                btn.parentNode.replaceChild(newBtn, btn);

                newBtn.addEventListener('click', function() {
                    var modeClass = modes[btnId];
                    if (wrapper.hasClass(modeClass)) {
                        wrapper.removeClass(modeClass).removeClass('mode-actions-active');
                    } else {
                        wrapper.removeClass(Object.values(modes).join(' '));
                        wrapper.addClass('mode-actions-active').addClass(modeClass);
                    }

                    setTimeout(function() { table.columns.adjust().draw(); }, 50);
                });
            }
        });

        var pendingAction = {};
        var modalConfirm = $('#confirmActionModal');
        var modalForm = $('#egresarModal');

        $('#tabla-trabajadores tbody').off('click').on('click', '.action-confirm-btn', function(e) {
            e.preventDefault();
            var btn = $(this);
            pendingAction = { id: btn.data('id'), acc: btn.data('acc') };
            $('#confirm-icon').attr('class', `confirm-icon-xl mb-3 ${btn.data('icon')} ${btn.data('col')}`);
            $('#confirm-title').text(btn.data('acc').toUpperCase());
            $('#trabajador-nombre-confirm').text(btn.data('nom'));
            $('#estatus-tipo-confirm').text(btn.data('tipo'));
            modalConfirm.modal('show');
        });

        $('#btn-confirm-accept').off('click').on('click', function() {
            modalConfirm.modal('hide');
            var id = pendingAction.id;
            var acc = pendingAction.acc;
            var url = '';

            var modalTitle = 'Motivo del Cambio';
            var placeholderText = 'Escriba la razón...';

            if (acc === 'egresar') {
                url = `/egresar_trabajador/${id}/`;
                modalTitle = 'Motivo del Egreso';
                placeholderText = 'Escriba la razón del egreso...';
            } else if (acc === 'reposo') {
                url = `/trabajador/${id}/reposar/`;
                modalTitle = 'Motivo del Reposo';
                placeholderText = 'Escriba el diagnóstico o razón del reposo...';
            } else if (acc === 'incapacitado') {
                url = `/trabajador/${id}/incapacitar/`;
                modalTitle = 'Motivo de la Incapacidad';
                placeholderText = 'Escriba la causa o razón de la incapacidad...';
            } else if (acc === 'suspender') {
                url = `/trabajador/${id}/suspender/`;
                modalTitle = 'Motivo de la Suspensión';
                placeholderText = 'Escriba la razón de la suspensión...';
            } else if (acc === 'jubilar') {
                url = `/trabajadores/jubilar/${id}/`;
                modalTitle = 'Confirmación de Jubilación';
                placeholderText = 'Observaciones o nota de jubilación (opcional)...';
            } else if (acc === 'fallecer') {
                url = `/trabajadores/fallecer/${id}/`;
                modalTitle = 'Registrar Fallecimiento';
                placeholderText = 'Observaciones o acta de defunción (opcional)...';
            }

            if (url) {
                $('#form-egresar').attr('action', url)[0].reset();
                $('#egresarModal .modal-title').html('<i class="fas fa-edit mr-2"></i>' + modalTitle);
                $('#form-egresar textarea[name="motivo_egreso"]').attr('placeholder', placeholderText);
                modalForm.modal('show');
            }
        });

        window.table = table;

        $('#btn-toggle-search').off('click').on('click', function() {
            $('#buscador-cedula').slideToggle(200, function() {
                if($(this).is(':visible')) $('#input-buscar-cedula').focus();
            });
        });

        $('#btn-cerrar-buscador').off('click').on('click', function() {
            $('#input-buscar-cedula').val('');
            table.search('').draw();
            $('#buscador-cedula').slideUp(200);
        });

        $('#input-buscar-cedula').off('keyup').on('keyup', function(e) {
            if (e.key === 'Escape') {
                $('#input-buscar-cedula').val('');
                table.search('').draw();
                $('#buscador-cedula').slideUp(200);
            } else if (e.key === 'Enter' || this.value === '') {
                table.search(this.value).draw();
            }
        });

        setTimeout(function() {
            $('#tabla-container').css('opacity', '1');
            if(table) table.columns.adjust();
        }, 200);
    }

    initActivos();

})();

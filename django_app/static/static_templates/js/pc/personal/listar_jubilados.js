(function() {
    var $ = window.jqMaestro || window.jQuery || window.$;
    var table;

    window.scrollCarousel = function(id, dir) { var wrap = document.querySelector(`[data-carousel-id="${id}"] .buttons-carousel-wrapper`); if(wrap) wrap.scrollLeft += (dir === 'left' ? -200 : 200); };
    function truncate(str, n) { return escaparHtml((str && str.length > n) ? str.substr(0, n - 1) + '...' : (str || '-')); }
    function safe(val) { return val ? escaparHtml(val) : '-'; }

    function initJubilados() {

        if (!$.fn.DataTable) { setTimeout(initJubilados, 200); return; }

        if ($.fn.DataTable.isDataTable('#tabla-jubilados')) {
            $('#tabla-jubilados').DataTable().destroy();
            $('#tabla-jubilados').empty();
        }

        var dataSet = [];
        if (typeof trabajadores_json !== 'undefined') {
            dataSet = trabajadores_json;
        } else if (window.trabajadores_json) {
            dataSet = window.trabajadores_json;
        }
        window.trabajadores_json = dataSet;
        window.jubilados_json = dataSet;

        console.log("Datos Jubilados encontrados:", dataSet.length);

        table = $('#tabla-jubilados').DataTable({
            data: dataSet,
            deferRender: true,

            scroller: { loadingIndicator: true, displayBuffer: 4 },
            scrollY: '55vh',
            scrollX: true,
            scrollCollapse: true,

            paging: true, info: true, searching: true, dom: 't',
            ordering: true,
            language: { "emptyTable": "No hay jubilados", "info": "Mostrando _START_ a _END_", "zeroRecords": "Sin coincidencias" },

            columnDefs: [{ targets: [0, 1, 2, 3, 4, 5], visible: true }, { targets: '_all', visible: false, defaultContent: '-' }],
            columns: [
                {
                    data: null, className: 'acciones-td text-center',
                    render: function(data, type, row) {
                        return `<button class="btn btn-info btn-sm rounded-circle btn-ver-detalles mr-1" data-id="${row.id}" title="Ver Detalles"><i class="fas fa-eye"></i></button>`;
                    }
                },
                { data: null, className: 'text-center font-weight-bold', render: function (data, type, row, meta) { return meta.row + 1; } },
                { data: 'cedula', className: 'text-center', render: safe },
                { data: 'nombres', className: 'font-weight-bold', render: safe },
                { data: 'apellidos', className: 'font-weight-bold', render: safe },
                { data: 'cargo_nombre', render: safe },
                { data: 'sexo_display', className: 'text-center', render: safe },
                { data: 'edad', className: 'text-center' },
                { data: 'fecha_nacimiento_str', className: 'text-center', render: safe },
                { data: 'dependencia', render: safe },
                { data: 'fecha_ingreso_str', className: 'text-center', render: safe },
                { data: 'años_servicio', className: 'text-center' },
                { data: 'estatus', className: 'text-center', render: function(data) { return `<span class="badge badge-info px-2">${data ? data.toUpperCase() : ''}</span>`; } },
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
                { data: 'fecha_egreso_str', className: 'text-center font-weight-bold', render: safe },
                { data: 'ubicacion_fisica', render: safe },
                { data: 'funciones_descripcion', render: function(data) { return `<span title="${escaparHtml(data||'')}">${truncate(data, 25)}</span>`; } },
                { data: 'direccion', render: function(data) { return `<span title="${escaparHtml(data||'')}">${truncate(data, 20)}</span>`; } },
                { data: 'telefono', render: safe },
                { data: 'correo', render: safe },
                { data: 'grado_instruccion_nombre', render: safe },
                { data: 'tipo_personal', render: safe },
                { data: 'codigo', render: safe },
                { data: 'centro_votacion', render: safe },
                { data: 'serial_carnet', render: safe },
                { data: 'codigo_carnet', render: safe }
            ]
        });

        if (window.initFiltroCompletitud) {
            window.initFiltroCompletitud(table, 12);
        }

        if (window.initModoVista) {
            window.initModoVista(table);
        }

        requestAnimationFrame(function() {
            table.columns.adjust();
            setTimeout(function() { table.columns.adjust(); }, 120);
        });
        var resizeTimer;
        $(window).off('resize.asic_listar_jubilados').on('resize.asic_listar_jubilados', function() {
            clearTimeout(resizeTimer);
            resizeTimer = setTimeout(function() { table.columns.adjust(); }, 120);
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

        setTimeout(function(){ $('#tabla-container').css('opacity', '1'); if(table) table.columns.adjust(); }, 200);
    }
    initJubilados();
})();

        const _rawTrabajadores = JSON.parse(document.getElementById("trabajadores-data-raw").textContent);
        window.WORKER_DATA = typeof _rawTrabajadores === "string" ? JSON.parse(_rawTrabajadores) : _rawTrabajadores;

function safe(val) { return val ? escaparHtml(val) : ''; }

$(document).ready(function() {
    var table = $('#tabla-suspendidos').DataTable({
        data: window.WORKER_DATA,
        deferRender: true, scroller: true, scrollY: 'calc(100vh - 110px)', scrollX: true, scrollCollapse: true,
        ordering: false, paging: true, info: true, searching: true,
        dom: "<'row px-3 pt-2'<'col-sm-12'f>><'row'<'col-sm-12't>><'row'<'col-sm-12'i>>",
        language: { "search": "Buscar:", "zeroRecords": "No hay suspendidos", "info": "Mostrando _START_ al _END_ de _TOTAL_", "infoEmpty": "0 registros", "infoFiltered": "(filtrado de _MAX_ totales)" },
        columns: [
            { data: null, render: function (data, type, row, meta) { return meta.row + 1; } },
            { data: 'nombres', render: safe }, { data: 'apellidos', render: safe }, { data: 'cedula', render: safe }, { data: 'sexo_display', render: safe },
            { data: 'fecha_nacimiento_str', render: safe }, { data: 'edad' },
            { data: 'grado_instruccion_nombre', render: safe }, { data: 'cargo_nombre', render: safe }, { data: 'cargo_grado_nombre', render: safe },
            { data: 'tipo_personal', render: safe }, { data: 'codigo', render: safe }, { data: 'fecha_ingreso_str', render: safe }, { data: 'años_servicio' },
            { data: 'estatus', render: function(d) { return `<span class="badge badge-warning">${d ? d.toUpperCase() : ''}</span>`; } },
            { data: 'ubicacion_fisica', render: safe }, { data: 'dependencia', render: safe }, { data: 'funciones_descripcion', render: safe },
            { data: 'direccion', render: safe }, { data: 'telefono', render: safe }, { data: 'correo', render: safe },
            { data: 'centro_votacion', render: safe }, { data: 'codigo_carnet', render: safe }, { data: 'serial_carnet', render: safe },
            { data: 'fecha_egreso_str', className: 'font-weight-bold text-warning', render: safe },
            { data: 'motivo_egreso', render: safe }
        ]
    });
    $(window).on('resize', function () { table.columns.adjust().draw(); });
});

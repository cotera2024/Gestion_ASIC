function _escPlanilla(v) {
    if (typeof window.escaparHtml === 'function') return window.escaparHtml(v);
    if (v === null || v === undefined) return '';
    return String(v).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

var estructuraActual = [];
var planillaIdActual = null;
var CACHE_RESPUESTAS = {};
var dataTableInstance = null;
var pinnedTablePlanillas = null;
var MAPA_SELECCIONADOS = new Map();
var intentosBoot = 0;
var gestorPlanillas = null;

function _cerrarVisorPlanillaMovil(motivo) {
    $('#respuestasContainer').html(`<div class="d-flex flex-column align-items-center justify-content-center h-100 py-5 text-muted opacity-50"><i class="fas fa-trash-alt fa-3x mb-3 text-danger"></i><p>${_escPlanilla(motivo || 'Archivo movido a papelera.')}</p></div>`);
    $('#btnLlenarPlanilla, #btnAbrirExportar, #searchInput').prop('disabled', true);
    planillaIdActual = null;
    localStorage.removeItem('lastPlanillaId');
}

function bootPlanillas() {
    if (window.jQuery && typeof window.crearGestorCarpetas === 'function') {
        intentosBoot = 0;
        if ($.fn.tooltip) $('body').tooltip({ selector: '[data-toggle="tooltip"]' });

        gestorPlanillas = window.crearGestorCarpetas({
            modo: 'mobile',
            tipoItem: 'planilla',
            persistirCarpetaKey: 'lastFolderId',
            urls: {
                estado: '/planillas/estado/',
                mover: '/planillas/mover_planilla/',
                crear: '/planillas/crear_carpeta/',
                editar: '/planillas/editar_carpeta/',
            },
            selectores: {
                carruselCarpetas: '#mainFolderCarousel',
                carruselTarjetas: '#carruselPlanillas',
                contenedorCarpetasModal: '#carpetasScrollWrapper',
                zonaRestaurar: '#barRestore',
                emptyMsg: '#emptyFolderMsg',
                btnGeneral: '.btn-general',
            },
            etiquetas: {
                itemSingular: 'planilla',
                itemPlural: 'planillas',
                textoVacioCarpeta: 'Arrastra planillas hacia esta carpeta',
                textoSinVisibles: 'Sin archivos visibles.',
            },
            renderCardHtml: function (it, isSelected) {
                const idEsc = _escPlanilla(it.id);
                const nomEsc = _escPlanilla(it.nombre);
                const fecEsc = _escPlanilla(it.fecha);
                return `
                    <div class="planilla-card shadow-sm${isSelected ? ' active' : ''}" id="card_planilla_${idEsc}" data-id="${idEsc}" data-folder="${_escPlanilla(it.folder_id)}" onclick="seleccionarPlanilla(this, '${idEsc}')">
                        <div class="d-flex align-items-center justify-content-between mb-2">
                            <i class="fas fa-file-invoice text-primary" style="font-size: 1.4rem;"></i>
                            <small class="text-muted" style="font-size: 0.7rem;">${fecEsc}</small>
                        </div>
                        <h6 class="text-truncate font-weight-bold mb-0" style="font-size: 0.85rem;">${nomEsc}</h6>
                    </div>`;
            },
            getItemAbiertoId: function () { return planillaIdActual; },
            onCerrarVisor: function () { _cerrarVisorPlanillaMovil('La planilla actual fue movida a la papelera o eliminada.'); },
            onCarpetaFondoCambiada: function () {
                if (!planillaIdActual) {
                    $('#respuestasContainer').html('<div class="d-flex flex-column align-items-center justify-content-center h-100 py-5 text-muted opacity-50"><i class="fas fa-folder-open fa-3x mb-3"></i><p class="small">Selecciona una planilla.</p></div>');
                    $('#btnLlenarPlanilla, #btnAbrirExportar, #searchInput').prop('disabled', true);
                }
            },
        });

        let p = localStorage.getItem('lastPlanillaId');
        if (p) {
            let c = $(`.planilla-card[data-id="${p}"]:visible`);
            if (c.length) seleccionarPlanilla(c[0], p);
        }

        $(document).off('click', '#btnLlenarPlanilla').on('click', '#btnLlenarPlanilla', function () {
            $('#editId').val('');
            $('#modalTitulo').html('Nuevo Registro');
            renderizarFormulario({});
        });

        $(document).off('keyup', '#searchInput').on('keyup', '#searchInput', function () {
            if (dataTableInstance) dataTableInstance.search(this.value).draw();
        });
    } else {
        intentosBoot++;
        if (intentosBoot < 40) setTimeout(bootPlanillas, 50);
    }
}

$(document).ready(bootPlanillas);

function filtrarPorCarpeta(fid) { if (gestorPlanillas) gestorPlanillas.filtrarFondo(fid); }
function crearCarpeta() { if (gestorPlanillas) gestorPlanillas.guardarCarpetaAjax(); }
function abrirGestorArchivos() { if (gestorPlanillas) { gestorPlanillas.verContenidoCarpeta('0'); gestorPlanillas.abrirGestor(); } }
function verContenidoCarpeta(fid) { if (gestorPlanillas) gestorPlanillas.verContenidoCarpeta(fid); }
function verPapelera() { if (gestorPlanillas) gestorPlanillas.verPapelera(); }
function eliminarDefinitivo(e, t, id) { if (gestorPlanillas) gestorPlanillas.eliminarDefinitivo(e, t, id); }
function vaciarPapelera() { if (gestorPlanillas) gestorPlanillas.vaciarPapelera(); }
function restaurarItemDirecto(e, t, id) { if (gestorPlanillas) gestorPlanillas.restaurarItemDirecto(e, t, id); }
function eliminarCarpetaRapido(e, id) { if (gestorPlanillas) gestorPlanillas.eliminarCarpetaRapido(e, id); }

window.filtrarPorCarpeta = filtrarPorCarpeta;
window.verContenidoCarpeta = verContenidoCarpeta;
window.verPapelera = verPapelera;
window.restaurarItemDirecto = restaurarItemDirecto;
window.eliminarCarpetaRapido = eliminarCarpetaRapido;
window.eliminarDefinitivo = eliminarDefinitivo;
window.vaciarPapelera = vaciarPapelera;
window.crearCarpeta = crearCarpeta;
window.abrirGestorArchivos = abrirGestorArchivos;

function setTableMode(mode) {
    $('.mode-btn').removeClass('active'); $(`.btn-mode-${mode}`).addClass('active');
    const container = $('#respuestasContainer'); container.removeClass('table-mode-select table-mode-edit table-mode-delete'); container.addClass(`table-mode-${mode}`);
    if(mode === 'select') { $('#toolsSelectionMode').show(); $('#lblVistaDatos').hide(); } else { $('#toolsSelectionMode').hide(); $('#lblVistaDatos').show(); }
}

function seleccionarTodo() {
    if(!dataTableInstance) return;

    const filteredData = dataTableInstance.rows({ filter: 'applied' }).data();

    filteredData.each(function (row) {
        const id = String(row.id);
        let infoParts = [];
        estructuraActual.forEach(c => {
            if(c.label && !['header','paragraph'].includes(c.type) && row.datos[c.name]) {
                infoParts.push(row.datos[c.name]);
            }
        });
        if(infoParts.length === 0) infoParts.push("Registro #" + id);

        MAPA_SELECCIONADOS.set(id, infoParts.join(" | "));
    });

    $('.row-check').prop('checked', true);
    $('#tablaDatosDT tbody tr').addClass('selected-row');

    actualizarPanelSeleccionados();
    avisar(`¡${filteredData.length} registros seleccionados!`, 'info');
}

function deseleccionarTodo() {
    MAPA_SELECCIONADOS.clear();
    $('.row-check').prop('checked', false);
    $('#tablaDatosDT tbody tr').removeClass('selected-row');
    actualizarPanelSeleccionados();
    avisar('Selección limpiada', 'info');
}

$(document).off('change', '.row-check').on('change', '.row-check', function() {
    var id = String($(this).val());
    var tr = $(this).closest('tr');
    if ($(this).is(':checked')) {
        var label = $(this).attr('data-label');
        MAPA_SELECCIONADOS.set(id, label);
        tr.addClass('selected-row');
    } else {
        MAPA_SELECCIONADOS.delete(id);
        tr.removeClass('selected-row');
    }
    actualizarPanelSeleccionados();
});

function seleccionarPlanilla(c, id) {
    $('.planilla-card').removeClass('active'); $(c).addClass('active'); planillaIdActual=id; localStorage.setItem('lastPlanillaId', id);
    $('#btnLlenarPlanilla, #btnAbrirExportar, #searchInput').prop('disabled',false); $('#searchInput').val('');
    limpiarSeleccion(); cargarDatosPlanilla(id);
}

function cargarDatosPlanilla(id) {
    if (dataTableInstance) { dataTableInstance.destroy(); dataTableInstance = null; }
    $('#respuestasContainer').empty();
    $('#respuestasContainer').html('<div class="py-5 text-center"><div class="spinner-border text-primary"></div></div>');
    CACHE_RESPUESTAS={};
    const currentMode = $('.mode-btn.active').hasClass('btn-mode-edit') ? 'edit' : ($('.mode-btn.active').hasClass('btn-mode-delete') ? 'delete' : 'select');
    setTableMode(currentMode);
    $.post("", {'accion':'obtener_respuestas', 'planilla_id':id, 'csrfmiddlewaretoken': window.CSRF_TOKEN}, function(res){
        if(res.status==='ok') { estructuraActual=res.campos; renderizarTabla(res.respuestas, res.campos); }
    });
}

function renderizarTabla(respuestas, campos) {
    if (typeof $.fn.DataTable === 'undefined') {
        setTimeout(() => renderizarTabla(respuestas, campos), 50);
        return;
    }

    const container = $('#respuestasContainer'); container.empty();
    if (respuestas.length === 0) { container.html(`<div class="text-center py-5 text-muted small">Planilla vacía</div>`); dataTableInstance = null; return; }

    container.append('<table id="tablaDatosDT" class="table table-bordered table-striped spreadsheet-table" style="width:100%"></table>');

    let columnas = [
        {
            data: null, title: "ACCIONES", orderable: false, className: "text-center", width: "100px",
            render: function(data, type, row) {
                const isChecked = MAPA_SELECCIONADOS.has(String(row.id)) ? 'checked' : '';
                let infoParts = [];
                campos.forEach(c => { if(c.label && !['header','paragraph'].includes(c.type) && row.datos[c.name]) infoParts.push(row.datos[c.name]); });
                if(infoParts.length === 0) infoParts.push("Registro #" + row.id);
                let labelVisual = _escPlanilla(infoParts.join(" | "));
                return `<div class="action-wrap-select"><input type="checkbox" class="row-check" value="${row.id}" data-label="${labelVisual}" ${isChecked}></div><div class="action-wrap-edit"><span class="action-icon icon-edit" onclick="prepararEdicion(${row.id})"><i class="fas fa-pencil-alt"></i></span></div><div class="action-wrap-delete"><span class="action-icon icon-delete" onclick="eliminarRespuesta(${row.id})"><i class="fas fa-trash"></i></span></div>`;
            }
        },
        { data: null, title: "N°", width: "50px", className: "text-center bg-light font-weight-bold", render: function (data, type, row, meta) { return meta.row + 1; } }
    ];
    campos.forEach(c => {
        if(c.label && !['header','paragraph'].includes(c.type)) {
            columnas.push({
                title: _escPlanilla(c.label), data: `datos.${c.name}`, defaultContent: "",
                render: function(data, type, row) {
                    if(data === null || data === undefined || data === "") return "";
                    if (type !== 'display') return Array.isArray(data) ? data.join(', ') : String(data);
                    if (c.type === 'date' && c.date_accion === 'edad') return calcularEdadParaTabla(data);
                    if (c.type === 'text' && c.rango_accion === 'clasificador') return aplicarClasificadorTabla(data, c.rango_reglas);
                    if (c.type === 'number' && c.unidad_texto && window.ASICMotorPlanillas && typeof window.ASICMotorPlanillas.formatearUnidad === 'function') {
                        return _escPlanilla(window.ASICMotorPlanillas.formatearUnidad(data, c));
                    }
                    if(Array.isArray(data)) return _escPlanilla(data.join(', '));
                    return _escPlanilla(data);
                }
            });
        }
    });

    dataTableInstance = $('#tablaDatosDT').DataTable({
        data: respuestas, columns: columnas, deferRender: true, scrollY: "500px", scrollX: true, autoWidth: false,
        scroller: { displayBuffer: 4 }, scrollCollapse: true, ordering: false, dom: 'ti',
        language: { "processing": "Procesando...", "lengthMenu": "Mostrar _MENU_ registros", "zeroRecords": "No se encontraron resultados", "emptyTable": "Ningún dato disponible en esta tabla", "info": "Mostrando registros del _START_ al _END_ de un total de _TOTAL_ registros", "infoEmpty": "Mostrando registros del 0 al 0 de un total de 0 registros", "infoFiltered": "(filtrado de un total de _MAX_ registros)", "search": "Buscar:", "loadingRecords": "Cargando...", "paginate": { "first": "Primero", "last": "Último", "next": "Siguiente", "previous": "Anterior" } },

        rowCallback: function(row, data) {
            if (MAPA_SELECCIONADOS.has(String(data.id))) {
                $(row).find('.row-check').prop('checked', true);
                $(row).addClass('selected-row');
            } else {
                $(row).find('.row-check').prop('checked', false);
                $(row).removeClass('selected-row');
            }
        },
        initComplete: function() {
            var api = this.api();
            setTimeout(function() {
                api.columns.adjust();
                if(api.scroller) { api.scroller.measure(false); }
                $(window).trigger('resize');
                $('.dataTables_scrollBody').off('scroll.dtSync').on('scroll.dtSync', function() { let scrollLeftPos = $(this).scrollLeft(); $('.dataTables_scrollHead').scrollLeft(scrollLeftPos); });
            }, 300);
        }
    });
    CACHE_RESPUESTAS = {}; respuestas.forEach(r => { CACHE_RESPUESTAS[r.id] = r.datos; });
}

function actualizarPanelSeleccionados() {
    const count = MAPA_SELECCIONADOS.size;
    $('#countGlobal').text(count);
    $('#badgeTotalSel').text(count);

    const panel = $('#panelSeleccionados');
    const lista = $('#listaSeleccionados');

    if (count > 0) {
        panel.show();

        if (!$.fn.DataTable.isDataTable('#pinned-table-planillas')) {
            lista.empty().append('<table id="pinned-table-planillas" class="table table-sm table-borderless m-0" style="width:100%"></table>');
            pinnedTablePlanillas = $('#pinned-table-planillas').DataTable({
                data: [],
                deferRender: true,
                scrollY: "160px",
                scrollX: false,
                scroller: { displayBuffer: 4, boundaryScale: 0.5 },
                dom: 't',
                ordering: false,
                language: { zeroRecords: "Vacío" },
                columns: [
                    {
                        data: 'texto',
                        render: function(d) {
                            return `<div style="white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:80vw; font-size:13px; font-weight:bold; font-family:'Courier New', monospace;">${_escPlanilla(d)}</div>`;
                        }
                    },
                    {
                        data: 'id', width: "50px", className: "text-center",
                        render: function(d) {
                            return `<i class="fas fa-times text-danger btn-remove-item" style="cursor:pointer; font-size:18px; padding:5px;" onclick="window.removerItemSeleccion('${d}')"></i>`;
                        }
                    }
                ]
            });
        }

        var arrayDatos = Array.from(MAPA_SELECCIONADOS.entries()).map(e => ({id: e[0], texto: e[1]}));
        pinnedTablePlanillas.clear().rows.add(arrayDatos).draw(false);
        pinnedTablePlanillas.columns.adjust();

        $('#btnAbrirExportar').prop('disabled', false);
    } else {
        panel.hide();
        if (pinnedTablePlanillas) pinnedTablePlanillas.clear().draw();
        $('#btnAbrirExportar').prop('disabled', true);
    }
}

window.removerItemSeleccion = function(id) {
    MAPA_SELECCIONADOS.delete(String(id));
    $(`.row-check[value="${id}"]`).prop('checked', false).closest('tr').removeClass('selected-row');
    actualizarPanelSeleccionados();
};
window.limpiarSeleccion = function() {
    MAPA_SELECCIONADOS.clear();
    $('.row-check').prop('checked', false);
    $('#tablaDatosDT tbody tr').removeClass('selected-row');
    actualizarPanelSeleccionados();
};

window.abrirModalExportar = function() {
    if(MAPA_SELECCIONADOS.size === 0) return alert("Selecciona al menos un registro.");
    $('#containerIdsOcultos').empty();
    MAPA_SELECCIONADOS.forEach((val, key) => { $('#containerIdsOcultos').append(`<input type="hidden" name="ids_filas" value="${key}">`); });
    $('#msgExportMode').html(`Se exportarán <b class="text-success">${MAPA_SELECCIONADOS.size}</b> registros seleccionados.`);

    $('#containerCheckboxes').empty();
    estructuraActual.forEach(c => {
        if(c.label && !['header','paragraph'].includes(c.type)) {
            const cName = _escPlanilla(c.name), cLabel = _escPlanilla(c.label);
            $('#containerCheckboxes').append(`
                <div class="col-md-6 mb-3 border-bottom pb-2">
                    <div class="custom-control custom-checkbox">
                        <input type="checkbox" class="custom-control-input col-field" id="exp_${cName}" name="mis_columnas" value="${cName}" checked>
                        <label class="custom-control-label font-weight-bold text-dark" for="exp_${cName}">${cLabel}</label>
                    </div>
                </div>
            `);
        }
    });

    $('#formExportar').attr('action', `/planillas/descargar/${planillaIdActual}/`);
    $('#modalExportar').modal('show');
};

$(document).on('change', '#checkAllExport', function() {
    $('.col-field').prop('checked', $(this).is(':checked'));
});

$(document).on('submit', '#formExportar', function(e) {
    e.preventDefault();
    $('#modalExportar').modal('hide');

    var form = this;
    if (window.ASICNativo) {
        form.submit();
        return;
    }

    $('#excel-reactor-overlay').css('display', 'flex').hide().fadeIn(300);

    fetch(form.action, { method: 'POST', body: new FormData(form) })
    .then(res => { if(!res.ok) throw new Error("Error en Servidor"); return res.blob(); })
    .then(blob => {
        var url = window.URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.style.display = 'none';
        a.href = url;
        a.download = "Reporte_Planillas_PC.xlsx";
        document.body.appendChild(a);

        setTimeout(() => {
            a.click();
            $('#excel-reactor-overlay').fadeOut(500);
            setTimeout(() => { window.URL.revokeObjectURL(url); $(a).remove(); }, 15000);
        }, 1200);
    })
    .catch(err => {
        console.error(err);
        alert("Fallo al generar Excel. Por favor, reintente.");
        $('#excel-reactor-overlay').fadeOut(300);
    });
});

function calcularEdadParaTabla(fechaStr) {
    if(!fechaStr) return '';
    try { let hoy = new Date(), cumple = new Date(fechaStr); if(isNaN(cumple.getTime())) return _escPlanilla(fechaStr); let edad = hoy.getFullYear() - cumple.getFullYear(); if (hoy.getMonth() < cumple.getMonth() || (hoy.getMonth() === cumple.getMonth() && hoy.getDate() < cumple.getDate())) edad--; return `<span class="badge badge-info">${edad} años</span>`; } catch(e) { return _escPlanilla(fechaStr); }
}
function aplicarClasificadorTabla(valor, reglasRaw) {
    if(!reglasRaw || !valor) return _escPlanilla(valor); if(isNaN(parseFloat(valor))) return _escPlanilla(valor);
    let num = parseFloat(valor), resultado = valor; const lineas = reglasRaw.split('\n');
    for(let linea of lineas) { if(linea.includes(':')) { const parts = linea.split(':'); if(num <= parseFloat(parts[0])) { resultado = parts[1]; break; } } }
    return `<span class="font-weight-bold text-dark">${_escPlanilla(resultado)}</span>`;
}
window.prepararEdicion = function(id) { $('#editId').val(id); $('#modalTitulo').html(`Editando #${id}`); renderizarFormulario(CACHE_RESPUESTAS[id]); };
function renderizarFormulario(d) {
    $('#form-render-wrap').empty().append('<form id="rendered-form"></form>'); const formElement = $('form#rendered-form');
    formElement.formRender({ formData: estructuraActual, dataType: 'json', i18n: { locale: 'es-ES', location: window.FORMBUILDER_URL } });
    iniciarLogicaExcel(formElement, estructuraActual, {
        valoresIniciales: d || null,
        esEdicion: Boolean(d),
        permitirAutocompletadoPersonal: true,
    });
    $('#modalPlanilla').modal('show');
}
function iniciarLogicaExcel($form, campos, opts) {
    if (window.ASICMotorPlanillas && typeof window.ASICMotorPlanillas.iniciarLogicaExcel === 'function') {
        window.ASICMotorPlanillas.iniciarLogicaExcel($form, campos, opts);
    }
}

$(document).off('click', '#btnGuardarPlanilla').on('click', '#btnGuardarPlanilla', function() {
    const btn = $(this); const form = document.getElementById('rendered-form');
    if($(form).find('.is-invalid:visible').length > 0) return alert("Corrige los campos marcados en rojo.");
    if(!form.checkValidity()){ form.reportValidity(); return; }
    btn.prop('disabled', true).find('.normal-text').addClass('d-none').end().find('.loading-text').removeClass('d-none'); $('#modalLoadingOverlay').fadeIn(200);
    const raw = $(form).serializeArray(); let d = {}; raw.forEach(x => { let n = x.name.replace('[]',''); if(d[n]){ if(!Array.isArray(d[n])) d[n] = [d[n]]; d[n].push(x.value); } else { d[n] = x.value; } });
    $.ajax({
        url: "", type: "POST",
        data: { 'accion': $('#editId').val()?'editar_respuesta':'guardar', 'respuesta_id': $('#editId').val(), 'planilla_id': planillaIdActual, 'datos': JSON.stringify(d), 'csrfmiddlewaretoken': window.CSRF_TOKEN },
        success: function(r) { if(r.status == 'ok') { avisar('Guardado correctamente', 'success'); $('#modalPlanilla').modal('hide'); cargarDatosPlanilla(planillaIdActual); } else avisar(r.msg || 'Error', 'danger'); },
        complete: function() { btn.prop('disabled', false).find('.normal-text').removeClass('d-none').end().find('.loading-text').addClass('d-none'); $('#modalLoadingOverlay').hide(); }
    });
});
window.eliminarRespuesta = function(id) {
    window.asicConfirm('¿Deseas eliminar este registro permanentemente?', { titulo: 'Eliminar registro', textoConfirmar: 'Eliminar' }).then(function(ok) {
        if (!ok) return;
        $.post(`/planillas/respuestas/eliminar/${id}/`, {csrfmiddlewaretoken: window.CSRF_TOKEN}).done(function(r) { if(r.success) { avisar('Eliminado', 'warning'); removerItemSeleccion(id); cargarDatosPlanilla(planillaIdActual); } });
    });
};

    $(document).ready(function() {

        $('#modalGestor, #modalNuevaCarpeta, #modalPlanilla, #modalExportar').appendTo('body');

        $('#modalNuevaCarpeta').on('show.bs.modal', function() {
            $('#modalGestor').css('opacity', '0.5');
        }).on('hidden.bs.modal', function() {
            $('#modalGestor').css('opacity', '1');
        });
    });

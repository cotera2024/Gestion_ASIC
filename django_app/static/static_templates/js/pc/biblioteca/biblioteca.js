function _escDoc(v) {
    if (typeof window.escaparHtml === 'function') return window.escaparHtml(v);
    if (v === null || v === undefined) return '';
    return String(v).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

let docAbiertoID = null;
let paginaActualIndex = 0, totalPaginas = 0, paginasDom = [];
let gestorDocs = null;

$(document).ready(function () {
    $('body').tooltip({ selector: '[data-toggle="tooltip"]' });

    gestorDocs = window.crearGestorCarpetas({
        modo: 'pc',
        tipoItem: 'documento',
        ocultarCarpetasEnPapelera: true,
        urls: {
            estado: '/api/biblioteca/estado/',
            mover: '/api/mover/',
            crear: '/api/crear_carpeta/',
            editar: '/api/editar_carpeta/',
        },
        selectores: {
            carruselCarpetas: '#mainFolderCarousel',
            carruselTarjetas: '#carruselDocs',
            contenedorCarpetasModal: '#zonaRestauracion',
            zonaRestaurar: '#cardRestaurarMasiva',
            emptyMsg: '#emptyMsg',
            btnGeneral: '.btn-general',
        },
        etiquetas: {
            itemSingular: 'documento',
            itemPlural: 'documentos',
            textoVacioCarpeta: 'Arrastra documentos hacia esta carpeta',
            textoSinVisibles: 'No hay documentos visibles en esta carpeta.',
        },
        renderCardHtml: function (it, isSelected) {
            const idEsc = _escDoc(it.id);
            const nomEsc = _escDoc(it.nombre);
            const fecEsc = _escDoc(it.fecha);
            const editableAttr = it.es_editable === false ? '0' : '1';
            const icono = it.es_editable === false
                ? '<i class="fas fa-file-pdf text-danger fa-2x"></i>'
                : '<i class="fas fa-file-alt text-primary fa-2x"></i>';
            return `
                <div class="doc-card${isSelected ? ' active' : ''}" id="card_${idEsc}" data-folder="${_escDoc(it.folder_id)}" data-es-editable="${editableAttr}" onclick="cargarDocumento(this, '${idEsc}')" title="Abrir para leer: ${nomEsc}">
                    <div class="d-flex justify-content-between mb-2">
                        ${icono}
                        <span class="badge badge-light border" style="font-size: 0.7rem;">${fecEsc}</span>
                    </div>
                    <h6 class="text-truncate font-weight-bold text-dark mb-0">${nomEsc}</h6>
                    <small class="text-muted">Clic para leer</small>
                </div>`;
        },
        getItemAbiertoId: function () { return docAbiertoID; },
        onCerrarVisor: function () {
            cerrarVisor();
            avisar('El documento actual fue movido a la papelera o eliminado', 'warning');
        },
    });
});

function cargarDocumento(card, id) {
    const idSolicitado = String(id);
    docAbiertoID = idSolicitado;
    $('.doc-card').removeClass('active');
    if (card) $(card).addClass('active');
    else $(`#card_${id}`).addClass('active');

    $('#empty-state').hide();
    $('#reader-view').show();
    $('#loader').css('display', 'flex');
    $('#paged-content').html('').hide();
    $('#pdf-container').html('').hide();
    $('#pagination-controls-top').hide();
    $('#pagination-controls-bottom').hide();
    $('html, body').animate({ scrollTop: $('#reader-view').offset().top - 80 }, 600);

    var esEditableAttr = $(card || `#card_${id}`).attr('data-es-editable');
    if (esEditableAttr === '0') {
        $('#btnReaderEdit').hide();
        $('#btnWordDl').hide();
    } else {
        $('#btnReaderEdit').show();
        $('#btnWordDl').show();
    }

    $.get(`/api/documento/${id}/contenido/`, function (d) {
        if (String(docAbiertoID) !== idSolicitado) return;
        $('#readerTitle').text(d.titulo);
        $('#raw-source').html(d.contenido);

        var esPdf = (d.adjunto_url && d.adjunto_url.toLowerCase().endsWith('.pdf')) || d.es_editable === false;
        if (esPdf) {
            $('#btnReaderEdit').hide();
            $('#btnWordDl').hide();

            var streamUrl = `/api/documento/${d.id}/pdf-stream/#toolbar=1&navpanes=0`;
            var iframe = `<iframe src="${streamUrl}" id="visorPdfFrame" style="width: 100%; height: calc(100vh - 140px); min-height: 800px; border: none; background: #525659;"></iframe>`;
            $('#pdf-container').html(iframe).show();
            $('#paged-content').hide();
            $('#pagination-controls-top, #pagination-controls-bottom').hide();
            $('#loader').fadeOut(150);
        } else {
            $('#btnReaderEdit').attr('href', `/documento/editar/${d.id}/`).show();
            $('#btnWordDl').show();
            $('#pdf-container').hide();
            $('#pagination-controls-top, #pagination-controls-bottom').hide();

            const hoja = document.createElement('article');
            hoja.className = 'documento-hoja-pc';
            hoja.innerHTML = d.contenido || '<p>&nbsp;</p>';
            hoja.querySelectorAll('table').forEach(function (tbl) {
                if (!tbl.parentElement || !tbl.parentElement.classList.contains('documento-tabla-wrap')) {
                    const wrap = document.createElement('div');
                    wrap.className = 'documento-tabla-wrap';
                    tbl.parentNode.insertBefore(wrap, tbl);
                    wrap.appendChild(tbl);
                }
            });

            const cont = document.getElementById('paged-content');
            cont.innerHTML = '';
            cont.appendChild(hoja);
            $(cont).show();
            $('#loader').fadeOut(150);
        }
    }).fail(function () {
        if (String(docAbiertoID) !== idSolicitado) return;
        $('#loader').fadeOut();
        avisar('No se pudo cargar el documento seleccionado', 'danger');
    });
}

function mostrarPaginaActual() {
    paginasDom.forEach(p => { p.style.display = 'none'; });
    if (paginasDom[paginaActualIndex]) {
        paginasDom[paginaActualIndex].style.display = 'block';
        paginasDom[paginaActualIndex].style.margin = '0 auto';
    }
    $('.page-counter-text').text(`${paginaActualIndex + 1} / ${totalPaginas}`);
}

function cambiarPagina(d) {
    let n = paginaActualIndex + d;
    if (n >= 0 && n < totalPaginas) {
        paginaActualIndex = n;
        mostrarPaginaActual();
        document.getElementById('reader-view').scrollTop = 0;
    }
}

function cerrarVisor() {
    if (document.fullscreenElement) document.exitFullscreen();
    $('#reader-view').hide();
    $('#empty-state').fadeIn();
    $('.doc-card').removeClass('active');
    docAbiertoID = null;
}

function alternarPantallaCompleta() {
    let e = document.getElementById('reader-view');
    if (!document.fullscreenElement) e.requestFullscreen();
    else document.exitFullscreen();
}

function descargarPDFReal() {
    if (docAbiertoID) {
        window.location.href = `/api/documento/${docAbiertoID}/pdf-stream/`;
        return;
    }
    var element = document.createElement('div');
    element.innerHTML = $('#raw-source').html();
    element.style.cssText = 'width:100%; font-family:Times New Roman; font-size:12pt; text-align:justify;';
    cargarLibreria(window.ASIC_LIBRERIAS.html2pdf).then(function () {
        html2pdf().set({
            margin: [15, 15, 15, 15],
            filename: $('#readerTitle').text() + '.pdf',
            html2canvas: { scale: 2 },
            jsPDF: { unit: 'mm', format: 'letter' },
        }).from(element).save();
    });
}

function exportarWord() {
    if ($('#btnWordDl').is(':hidden')) return;
    var h = "<html xmlns:o='urn:schemas-microsoft-com:office:office' xmlns:w='urn:schemas-microsoft-com:office:word'><head><meta charset='utf-8'><title>" + $('#readerTitle').text() + "</title></head><body>";
    var s = 'data:application/vnd.ms-word;charset=utf-8,' + encodeURIComponent(h + $('#raw-source').html() + '</body></html>');
    var a = document.createElement('a');
    document.body.appendChild(a);
    a.href = s;
    a.download = $('#readerTitle').text() + '.doc';
    a.click();
    document.body.removeChild(a);
}

function compartirCorreoASIC() {
    if (!docAbiertoID) return;
    var titulo = ($('#readerTitle').text() || 'Documento Institucional').trim();
    var asunto = 'Documento Institucional: ' + titulo;
    var cuerpo = 'Saludos cordiales.\n\nComparto el documento institucional adjunto «' + titulo + '» emitido desde el Sistema ASIC / CDI.\n\nAtentamente,\nGestión ASIC.';
    window.location.href = `/gmail/?documento_id=${encodeURIComponent(docAbiertoID)}&asunto=${encodeURIComponent(asunto)}&mensaje=${encodeURIComponent(cuerpo)}`;
}

function filtrarFondo(fid) { if (gestorDocs) gestorDocs.filtrarFondo(fid); }
function verContenidoCarpeta(fid) { if (gestorDocs) gestorDocs.verContenidoCarpeta(fid); }
function verPapelera() { if (gestorDocs) gestorDocs.verPapelera(); }
function crearCarpetaAjax() { if (gestorDocs) gestorDocs.guardarCarpetaAjax(); }
function vaciarPapelera() { if (gestorDocs) gestorDocs.vaciarPapelera(); }
function eliminarDefinitivo(e, t, i) { if (gestorDocs) gestorDocs.eliminarDefinitivo(e, t, i); }
function restaurarItemDirecto(e, t, i) { if (gestorDocs) gestorDocs.restaurarItemDirecto(e, t, i); }
function abrirGestorArchivos() { if (gestorDocs) gestorDocs.abrirGestor(); }

window.cargarDocumento = cargarDocumento;
window.cerrarVisor = cerrarVisor;
window.cambiarPagina = cambiarPagina;
window.mostrarPaginaActual = mostrarPaginaActual;
window.alternarPantallaCompleta = alternarPantallaCompleta;
window.descargarPDFReal = descargarPDFReal;
window.exportarWord = exportarWord;
window.compartirCorreoASIC = compartirCorreoASIC;
window.filtrarFondo = filtrarFondo;
window.verContenidoCarpeta = verContenidoCarpeta;
window.verPapelera = verPapelera;
window.crearCarpetaAjax = crearCarpetaAjax;
window.vaciarPapelera = vaciarPapelera;
window.eliminarDefinitivo = eliminarDefinitivo;
window.restaurarItemDirecto = restaurarItemDirecto;
window.abrirGestorArchivos = abrirGestorArchivos;

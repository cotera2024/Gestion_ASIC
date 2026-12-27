function _escDoc(v) {
    if (typeof window.escaparHtml === 'function') return window.escaparHtml(v);
    if (v === null || v === undefined) return '';
    return String(v).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

let docAbiertoID = null;
let currentPdfDoc = null;
let currentRenderTasks = [];
let gestorDocs = null;

$(document).ready(function () {
    if ($.fn.tooltip) {
        $('body').tooltip({ selector: '[data-toggle="tooltip"]' });
    }

    gestorDocs = window.crearGestorCarpetas({
        modo: 'mobile',
        tipoItem: 'documento',
        urls: {
            estado: '/api/biblioteca/estado/',
            mover: '/api/mover/',
            crear: '/api/crear_carpeta/',
            editar: '/api/editar_carpeta/',
        },
        selectores: {
            carruselCarpetas: '#mainFolderCarousel',
            carruselTarjetas: '#carruselDocs',
            contenedorCarpetasModal: '#carpetasScrollWrapper',
            zonaRestaurar: '#barRestore',
            emptyMsg: '#emptyFolderMsg',
            btnGeneral: '.btn-general',
        },
        etiquetas: {
            itemSingular: 'documento',
            itemPlural: 'documentos',
            textoVacioCarpeta: 'Arrastra documentos hacia esta carpeta',
            textoSinVisibles: 'No hay documentos en esta carpeta.',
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
                <div class="doc-card${isSelected ? ' active' : ''}" id="card_${idEsc}" data-folder="${_escDoc(it.folder_id)}" data-es-editable="${editableAttr}" onclick="abrirDocumentoPDF(this, '${idEsc}')">
                    <div class="d-flex justify-content-between mb-2">
                        ${icono}
                        <span class="badge badge-light border">${fecEsc}</span>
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

function abrirDocumentoPDF(card, id) {
    if (!id) return;
    const idSolicitado = String(id);
    docAbiertoID = idSolicitado;

    $('.doc-card').removeClass('active');
    if (card) $(card).addClass('active');
    else $(`#card_${id}`).addClass('active');

    $('#empty-state').hide();
    $('#reader-view').css('display', 'flex').show();
    $('#loader').css('display', 'flex').show();
    $('#scroll-container').html('');
    $('#page-count').text('');

    let cardEl = card ? $(card) : $(`#card_${id}`);
    let docTitle = (cardEl.length ? cardEl.find('h6').text().trim() : '') || 'Documento';
    $('#readerTitle').text(docTitle);

    let pdfUrl = `/api/documento/${id}/pdf-stream/`;
    $('#btnDownloadReal').attr('href', pdfUrl).attr('download', `${docTitle}.pdf`);

    let esEditable = cardEl.length ? cardEl.attr('data-es-editable') !== '0' : true;
    if (esEditable) {
        $('#btnReaderEdit').attr('href', `/documento/editar/${id}/`).show();
        $('#m_btnWordDl').show();
    } else {
        $('#btnReaderEdit').hide();
        $('#m_btnWordDl').hide();
    }

    $.get(`/api/documento/${id}/contenido/`, function (d) {
        if (String(docAbiertoID) !== idSolicitado) return;
        $('#raw-source').html(d.contenido || '');
        if (!d.es_editable || (d.adjunto_url && d.adjunto_url.toLowerCase().endsWith('.pdf'))) {
            $('#btnReaderEdit').hide();
            $('#m_btnWordDl').hide();
        } else {
            $('#m_btnWordDl').show();
        }
    });

    if ($('#reader-view').length) {
        let topOffset = $('#reader-view').offset().top - 70;
        $('html, body').animate({ scrollTop: Math.max(0, topOffset) }, 350);
    }

    if (currentRenderTasks && currentRenderTasks.length > 0) {
        currentRenderTasks.forEach(task => {
            try { if (task && task.cancel) task.cancel(); } catch (e) {}
        });
    }
    currentRenderTasks = [];
    currentPdfDoc = null;

    import(window.ASIC_LIBRERIAS.pdf).then(function (pdfjsLib) {
        pdfjsLib.GlobalWorkerOptions.workerSrc = window.ASIC_LIBRERIAS.pdfWorker;
        return pdfjsLib.getDocument({
            url: pdfUrl,
            withCredentials: true,
            wasmUrl: window.ASIC_LIBRERIAS.pdfWasm,
        }).promise;
    }).then(async function (pdfDoc) {
        if (String(docAbiertoID) !== idSolicitado) return;
        currentPdfDoc = pdfDoc;
        $('#loader').fadeOut(200);

        let numPages = pdfDoc.numPages;
        $('#page-count').text(`${numPages} ${numPages === 1 ? 'pág' : 'págs'}`);

        let container = document.getElementById('scroll-container');
        if (!container) return;
        container.innerHTML = '';

        for (let num = 1; num <= numPages; num++) {
            if (String(docAbiertoID) !== idSolicitado) return;
            let page = await pdfDoc.getPage(num);
            if (String(docAbiertoID) !== idSolicitado) return;
            let unscaledViewport = page.getViewport({ scale: 1.0 });

            let containerWidth = container.clientWidth || (window.innerWidth - 30);
            let targetWidth = Math.max(260, containerWidth - 16);
            let scale = targetWidth / unscaledViewport.width;
            if (!scale || scale <= 0) scale = 1.0;

            let pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
            let scaledViewport = page.getViewport({ scale: scale * pixelRatio });

            let pageWrapper = document.createElement('div');
            pageWrapper.className = 'pdf-page-wrapper mb-3 text-center';

            let canvas = document.createElement('canvas');
            canvas.className = 'pdf-page-canvas shadow-sm rounded bg-white';
            canvas.style.width = `${Math.round(unscaledViewport.width * scale)}px`;
            canvas.style.maxWidth = '100%';
            canvas.style.height = 'auto';
            canvas.style.display = 'block';
            canvas.style.margin = '0 auto';

            let ctx = canvas.getContext('2d');
            canvas.height = scaledViewport.height;
            canvas.width = scaledViewport.width;

            pageWrapper.appendChild(canvas);
            container.appendChild(pageWrapper);

            let renderTask = page.render({ canvas: canvas, canvasContext: ctx, viewport: scaledViewport });
            currentRenderTasks.push(renderTask);
            await renderTask.promise;
        }
    }).catch(function (error) {
        if (String(docAbiertoID) !== idSolicitado) return;
        console.error('Error al cargar PDF con PDF.js:', error);
        $('#loader').hide();
        const htmlRespaldo = ($('#raw-source').html() || '').trim();
        if (htmlRespaldo && esEditable) {
            $('#scroll-container').html(
                `<div class="bg-white rounded shadow-sm p-3 mx-1 my-2" style="color:#111827; font-size:0.95rem; line-height:1.55; overflow-wrap:break-word; overflow-x:auto;">${htmlRespaldo}</div>`
            );
            return;
        }
        $('#scroll-container').html(`
            <div class="alert alert-danger m-3 text-center rounded-3 p-3">
                <i class="fas fa-exclamation-circle fa-2x mb-2 text-danger"></i>
                <p class="mb-2 font-weight-bold">No se pudo cargar la vista previa del documento.</p>
                <div class="d-flex justify-content-center gap-2 mt-2">
                    <a href="${pdfUrl}" class="btn btn-primary btn-sm" download>
                        <i class="fas fa-download mr-1"></i> Descargar PDF
                    </a>
                </div>
            </div>
        `);
    });
}

function cerrarVisor() {
    if (document.fullscreenElement) {
        try { document.exitFullscreen(); } catch (e) {}
    }
    if (currentRenderTasks && currentRenderTasks.length > 0) {
        currentRenderTasks.forEach(task => {
            try { if (task && task.cancel) task.cancel(); } catch (e) {}
        });
    }
    currentRenderTasks = [];
    currentPdfDoc = null;
    $('#reader-view').hide();
    $('#empty-state').fadeIn();
    $('.doc-card').removeClass('active');
    $('#scroll-container').html('');
    docAbiertoID = null;
}

function alternarPantallaCompleta() {
    let e = document.getElementById('reader-view');
    if (!e) return;
    if (!document.fullscreenElement) {
        if (e.requestFullscreen) e.requestFullscreen();
        else if (e.webkitRequestFullscreen) e.webkitRequestFullscreen();
    } else {
        if (document.exitFullscreen) document.exitFullscreen();
        else if (document.webkitExitFullscreen) document.webkitExitFullscreen();
    }
}

function descargarPDFReal() {
    if (docAbiertoID) {
        window.location.href = `/api/documento/${docAbiertoID}/pdf-stream/`;
    }
}

function exportarWord() {
    if (!docAbiertoID) return;
    if ($('#m_btnWordDl').is(':hidden')) return;
    if (window.ASICNativo) {
        window.location.href = `/api/documento/${docAbiertoID}/word/`;
        return;
    }
    let docTitle = ($('#readerTitle').text() || 'Documento').trim();
    let contenido = $('#raw-source').html() || '';
    let h = "<html xmlns:o='urn:schemas-microsoft-com:office:office' xmlns:w='urn:schemas-microsoft-com:office:word'><head><meta charset='utf-8'><title>" + docTitle + "</title></head><body>";
    let s = 'data:application/vnd.ms-word;charset=utf-8,' + encodeURIComponent(h + contenido + '</body></html>');
    let a = document.createElement('a');
    document.body.appendChild(a);
    a.href = s;
    a.download = docTitle + '.doc';
    a.click();
    document.body.removeChild(a);
}

function compartirCorreoASIC() {
    if (!docAbiertoID) return;
    let titulo = ($('#readerTitle').text() || 'Documento Institucional').trim();
    let asunto = 'Documento Institucional: ' + titulo;
    let cuerpo = 'Saludos cordiales.\n\nComparto el documento institucional adjunto «' + titulo + '» emitido desde el Sistema ASIC / CDI.\n\nAtentamente,\nGestión ASIC.';
    window.location.href = `/gmail/?documento_id=${encodeURIComponent(docAbiertoID)}&asunto=${encodeURIComponent(asunto)}&mensaje=${encodeURIComponent(cuerpo)}`;
}

function filtrarFondo(fid) { if (gestorDocs) gestorDocs.filtrarFondo(fid); }
function verContenidoCarpeta(fid) { if (gestorDocs) gestorDocs.verContenidoCarpeta(fid); }
function verPapelera() { if (gestorDocs) gestorDocs.verPapelera(); }
function crearCarpetaAjax() { if (gestorDocs) gestorDocs.guardarCarpetaAjax(); }
function vaciarPapelera() { if (gestorDocs) gestorDocs.vaciarPapelera(); }
function eliminarDefinitivo(e, t, i) { if (gestorDocs) gestorDocs.eliminarDefinitivo(e, t, i); }
function restaurarItemDirecto(e, t, i) { if (gestorDocs) gestorDocs.restaurarItemDirecto(e, t, i); }
function eliminarCarpetaRapido(e, i) { if (gestorDocs) gestorDocs.eliminarCarpetaRapido(e, i); }
function abrirGestorArchivos() { if (gestorDocs) gestorDocs.abrirGestor(); }

window.abrirDocumentoPDF = abrirDocumentoPDF;
window.cargarDocumento = abrirDocumentoPDF;
window.cerrarVisor = cerrarVisor;
window.alternarPantallaCompleta = alternarPantallaCompleta;
window.abrirGestorArchivos = abrirGestorArchivos;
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
window.eliminarCarpetaRapido = eliminarCarpetaRapido;
if (typeof showToast === 'function') window.showToast = showToast;

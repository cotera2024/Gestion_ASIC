(function () {
    'use strict';

    function inicializarImportadorDocumentos() {
        const dropzone = document.getElementById('faseDropzoneImportar');
        const fileInput = document.getElementById('inputImportarArchivo');
        const faseDatos = document.getElementById('faseDatosImportar');
        const accionesFin = document.getElementById('accionesFinalesImportar');
        const modalImportar = document.getElementById('modalImportarDocumento');

        if (!dropzone || !fileInput) return;

        const formatosPermitidos = ['.pdf', '.docx', '.txt', '.png', '.jpg', '.jpeg', '.webp'];
        const maxTamanoBytes = 25 * 1024 * 1024;

        function actualizarAvisoSegunFormato(nombreArchivo) {
            const nombre = (nombreArchivo || '').toLowerCase();
            const avisos = {
                pdf: document.getElementById('avisoImportacionPdf'),
                editable: document.getElementById('avisoImportacionEditable'),
                img: document.getElementById('avisoImportacionImagen'),
            };
            Object.values(avisos).forEach(el => {
                if (el) {
                    el.style.setProperty('display', 'none', 'important');
                    el.classList.add('d-none');
                }
            });
            if (!nombre) return;
            let destino = null;
            if (nombre.endsWith('.pdf')) destino = avisos.pdf;
            else if (nombre.endsWith('.docx') || nombre.endsWith('.txt')) destino = avisos.editable;
            else if (['.jpg', '.jpeg', '.png', '.webp'].some(e => nombre.endsWith(e))) destino = avisos.img;

            if (destino) {
                destino.style.setProperty('display', 'flex', 'important');
                destino.classList.remove('d-none');
            }
        }

        function procesarArchivo(file) {
            if (!file) return;
            if (file.size > maxTamanoBytes) {
                if (typeof window.avisar === 'function') window.avisar('El archivo supera el límite de 25 MB.', 'danger');
                else alert('El archivo supera el límite de 25 MB.');
                window.reiniciarImportador();
                return;
            }
            const nombre = (file.name || '').toLowerCase();
            if (!formatosPermitidos.some(ext => nombre.endsWith(ext))) {
                if (typeof window.avisar === 'function') window.avisar('Formato no soportado. Usa PDF, DOCX, TXT o imagen.', 'danger');
                else alert('Formato no soportado. Usa PDF, DOCX, TXT o imagen.');
                window.reiniciarImportador();
                return;
            }

            const tamanoMB = (file.size / (1024 * 1024)).toFixed(2) + ' MB';
            const resumenNombre = document.getElementById('resumenNombreArchivo');
            if (resumenNombre) resumenNombre.textContent = `${file.name} (${tamanoMB})`;

            dropzone.classList.add('d-none');
            if (faseDatos) faseDatos.classList.remove('d-none');
            if (accionesFin) accionesFin.classList.remove('d-none');
            actualizarAvisoSegunFormato(file.name);

            const inputTitulo = document.getElementById('inputTituloImportar');
            if (inputTitulo) {
                const idx = file.name.lastIndexOf('.');
                const base = idx > 0 ? file.name.substring(0, idx) : file.name;
                const limpio = base.replace(/[-_]+/g, ' ').trim();
                inputTitulo.value = limpio ? limpio.charAt(0).toUpperCase() + limpio.slice(1) : 'Documento Importado';
                inputTitulo.focus();
            }
        }

        window.reiniciarImportador = function () {
            fileInput.value = '';
            dropzone.classList.remove('d-none');
            if (faseDatos) faseDatos.classList.add('d-none');
            if (accionesFin) accionesFin.classList.add('d-none');
            actualizarAvisoSegunFormato('');
        };

        ['dragenter', 'dragover'].forEach(evt => {
            dropzone.addEventListener(evt, function (e) {
                e.preventDefault();
                e.stopPropagation();
                dropzone.style.background = '#e0f2fe';
            });
        });

        ['dragleave', 'dragend'].forEach(evt => {
            dropzone.addEventListener(evt, function (e) {
                e.preventDefault();
                e.stopPropagation();
                dropzone.style.background = '#f0f9ff';
            });
        });

        dropzone.addEventListener('drop', function (e) {
            e.preventDefault();
            e.stopPropagation();
            dropzone.style.background = '#f0f9ff';
            if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length > 0) {
                const file = e.dataTransfer.files[0];
                try {
                    const dt = new DataTransfer();
                    dt.items.add(file);
                    fileInput.files = dt.files;
                } catch (err) {}
                procesarArchivo(file);
            }
        });

        fileInput.addEventListener('change', function () {
            if (fileInput.files && fileInput.files.length > 0) {
                procesarArchivo(fileInput.files[0]);
            }
        });

        if (modalImportar && typeof window.jQuery !== 'undefined') {
            window.jQuery(modalImportar).on('hidden.bs.modal', function () {
                window.reiniciarImportador();
            });
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', inicializarImportadorDocumentos);
    } else {
        inicializarImportadorDocumentos();
    }
})();

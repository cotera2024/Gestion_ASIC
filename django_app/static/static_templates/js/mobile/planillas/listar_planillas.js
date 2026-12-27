document.addEventListener('DOMContentLoaded', function () {
    function esc(v) {
        if (typeof window.escaparHtml === 'function') return window.escaparHtml(v);
        if (v === null || v === undefined) return '';
        return String(v)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    const typeConfig = {
        text: { label: 'Texto Corto', icon: 'fa-font', color: '#4e73df' },
        textarea: { label: 'Párrafo', icon: 'fa-align-left', color: '#4e73df' },
        number: { label: 'Numérico', icon: 'fa-calculator', color: '#1cc88a' },
        date: { label: 'Fecha', icon: 'fa-calendar-alt', color: '#f6c23e' },
        select: { label: 'Lista', icon: 'fa-list', color: '#36b9cc' },
        'checkbox-group': { label: 'Múltiple', icon: 'fa-check-square', color: '#36b9cc' },
        'radio-group': { label: 'Única', icon: 'fa-dot-circle', color: '#36b9cc' },
        header: { label: 'Título', icon: 'fa-heading', color: '#2c3e50' },
        paragraph: { label: 'Instrucciones', icon: 'fa-paragraph', color: '#858796' },
    };

    $('.btn-ver-detalles').on('click', function () {
        const id = $(this).data('id');
        const nombre = $(this).data('nombre');
        const esImportada = $(this).data('es-importada');

        $('#modalTitle').html(`<i class="fas fa-file-invoice mr-2"></i> ${esc(nombre)}`);
        const container = $('#contenedor-detalles');
        container.empty();

        if (esImportada === true || esImportada === 'true') {
            container.html(`
                <div class="text-center py-4">
                    <i class="fas fa-file-excel fa-3x text-success mb-2"></i>
                    <h6 class="text-dark font-weight-bold">Archivo Excel Importado</h6>
                    <p class="text-muted small mb-0">Puedes consultar y exportar sus registros desde la Biblioteca de Planillas.</p>
                </div>
            `);
            $('#modalDetalleTecnico').modal('show');
            return;
        }

        const elDatos = document.getElementById(id);
        const rawData = elDatos ? elDatos.textContent : '';
        let campos = [];
        try {
            campos = rawData ? JSON.parse(rawData) : [];
        } catch (e) {
            campos = [];
        }

        if (campos.length === 0) {
            container.html('<div class="text-center py-4 text-muted small">Esta planilla está vacía.</div>');
        } else {
            campos.forEach(campo => {
                const config = typeConfig[campo.type] || { label: 'Campo', icon: 'fa-cube', color: '#6e707e' };
                container.append(`
                    <div class="d-flex align-items-start py-2 border-bottom">
                        <div class="mr-3 text-center" style="width:32px; color:${config.color};">
                            <i class="fas ${config.icon}"></i>
                        </div>
                        <div class="flex-grow-1">
                            <div class="small font-weight-bold text-dark">${esc(campo.label || '(Elemento)')}</div>
                            <div class="text-muted" style="font-size:0.75rem;">${config.label}${campo.required ? ' · Obligatorio' : ''}</div>
                        </div>
                    </div>
                `);
            });
        }
        $('#modalDetalleTecnico').modal('show');
    });

    $('.btn-eliminar').on('click', function () {
        const id = $(this).data('id');
        const nombre = $(this).data('nombre');
        $('#nombre-eliminar').text(nombre);
        $('#form-eliminar').attr('action', `/planillas/eliminar/${id}/`);
        $('#modalEliminar').modal('show');
    });

    $('.custom-file-input').on('change', function () {
        const file = this.files && this.files[0];
        const fileName = file ? file.name : ($(this).val() || '').split('\\').pop();
        $(this).next('.custom-file-label').addClass('selected').text(fileName || 'Buscar...');
    });

    $('#formImportarExcel').on('submit', function (e) {
        e.preventDefault();
        const inputArchivo = this.querySelector('input[type="file"]');
        const archivo = inputArchivo && inputArchivo.files ? inputArchivo.files[0] : null;
        const progressBar = $('#upload-progress-bar');
        const progressWrapper = $('#progress-wrapper');
        const statusText = $('#progress-status');
        const btnSubmit = $('#btnSubirImport');

        if (!archivo) {
            progressWrapper.removeClass('d-none');
            statusText.text('Selecciona un archivo Excel (.xlsx o .xls).').removeClass('text-primary text-success').addClass('text-danger');
            return;
        }

        const nombreLower = (archivo.name || '').toLowerCase();
        if (!nombreLower.endsWith('.xlsx') && !nombreLower.endsWith('.xls')) {
            progressWrapper.removeClass('d-none');
            statusText.text('Solo se admiten archivos .xlsx o .xls.').removeClass('text-primary text-success').addClass('text-danger');
            return;
        }

        if (archivo.size > 5 * 1024 * 1024) {
            const mb = (archivo.size / (1024 * 1024)).toFixed(1);
            progressWrapper.removeClass('d-none');
            statusText.text(`El archivo supera el límite de 5 MB (${mb} MB).`).removeClass('text-primary text-success').addClass('text-danger');
            return;
        }

        const urlImportar = window.URL_IMPORTAR_EXCEL || '/planillas/importar/';
        const formData = new FormData(this);

        progressWrapper.removeClass('d-none');
        btnSubmit.prop('disabled', true).html('<i class="fas fa-spinner fa-spin mr-1"></i> Importando...');
        progressBar.css('width', '0%').removeClass('bg-success bg-danger').addClass('bg-primary');
        statusText.text('Subiendo archivo...').removeClass('text-danger text-success').addClass('text-primary');

        $.ajax({
            xhr: function () {
                const xhr = new window.XMLHttpRequest();
                xhr.upload.addEventListener('progress', function (evt) {
                    if (evt.lengthComputable) {
                        const pct = Math.round((evt.loaded / evt.total) * 100);
                        progressBar.css('width', pct + '%');
                        if (pct === 100) statusText.text('Procesando datos...');
                    }
                }, false);
                return xhr;
            },
            url: urlImportar,
            type: 'POST',
            data: formData,
            processData: false,
            contentType: false,
            success: function (res) {
                progressBar.removeClass('bg-primary').addClass('bg-success');
                statusText.text((res && res.msg) || 'Importación exitosa').removeClass('text-primary').addClass('text-success font-weight-bold');
                setTimeout(function () { location.reload(); }, 1200);
            },
            error: function (xhr) {
                progressBar.removeClass('bg-primary').addClass('bg-danger');
                const errorMsg = (xhr.responseJSON && xhr.responseJSON.msg) ? xhr.responseJSON.msg : 'Error de conexión o formato inválido';
                statusText.text('Error: ' + errorMsg).removeClass('text-primary').addClass('text-danger');
                btnSubmit.prop('disabled', false).html('Reintentar');
            },
        });
    });
});

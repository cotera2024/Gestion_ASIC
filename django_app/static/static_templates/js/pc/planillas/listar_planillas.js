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
        text: { label: 'Campo de Texto Corto', icon: 'fa-font', color: '#4e73df' },
        textarea: { label: 'Área de Texto (Párrafo)', icon: 'fa-align-left', color: '#4e73df' },
        number: { label: 'Dato Numérico / Cálculo', icon: 'fa-calculator', color: '#1cc88a' },
        date: { label: 'Selector de Fecha', icon: 'fa-calendar-alt', color: '#f6c23e' },
        select: { label: 'Lista Desplegable', icon: 'fa-list', color: '#36b9cc' },
        'checkbox-group': { label: 'Selección Múltiple (Check)', icon: 'fa-check-square', color: '#36b9cc' },
        'radio-group': { label: 'Selección Única (Radio)', icon: 'fa-dot-circle', color: '#36b9cc' },
        header: { label: 'Separador / Título', icon: 'fa-heading', color: '#2c3e50' },
        paragraph: { label: 'Instrucciones Estáticas', icon: 'fa-paragraph', color: '#858796' },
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
                <div class="text-center py-5">
                    <i class="fas fa-file-excel fa-4x text-success mb-3"></i>
                    <h5 class="text-dark font-weight-bold">Archivo Excel Importado</h5>
                    <p class="text-muted lead">Excel importado, no fue creado en el constructor.</p>
                    <div class="alert alert-light border mt-3 d-inline-block">
                        <small>Para ver los campos, descarga el reporte original o revisa la vista de registros.</small>
                    </div>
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
            container.html(`
                <div class="text-center py-5">
                    <i class="fas fa-ghost fa-3x text-gray-300 mb-3"></i>
                    <p class="text-muted">Esta planilla está vacía.</p>
                </div>
            `);
        } else {
            campos.forEach(campo => {
                const config = typeConfig[campo.type] || { label: 'Campo Personalizado', icon: 'fa-cube', color: '#6e707e' };
                let logicHtml = '';
                const logicItems = [];
                if (campo.required) logicItems.push('<span class="text-danger font-weight-bold"><i class="fas fa-asterisk"></i> Obligatorio</span>');
                if (campo.min) logicItems.push(`<span>Min: <b>${esc(campo.min)}</b></span>`);
                if (campo.max) logicItems.push(`<span>Max: <b>${esc(campo.max)}</b></span>`);
                if (logicItems.length > 0) logicHtml = `<div class="logic-box text-muted">${logicItems.join(' &nbsp;|&nbsp; ')}</div>`;

                let optionsHtml = '';
                if (campo.values && campo.values.length > 0) {
                    optionsHtml = '<div class="options-grid">';
                    campo.values.forEach(opt => {
                        optionsHtml += `<span class="option-pill">${esc(opt.label)}</span>`;
                    });
                    if (campo.other) optionsHtml += '<span class="option-pill bg-warning text-white">Opción: "Otros" habilitada</span>';
                    optionsHtml += '</div>';
                }

                const row = `
                    <div class="detail-row">
                        <div class="detail-icon" style="color: ${config.color}; background-color: ${config.color}15;">
                            <i class="fas ${config.icon}"></i>
                        </div>
                        <div class="detail-content">
                            <span class="detail-type" style="color:${config.color}">${config.label}</span>
                            <span class="detail-label">${esc(campo.label || '(Elemento decorativo)')}</span>
                            ${campo.description ? `<small class="text-muted d-block mt-1"><i class="fas fa-info-circle"></i> ${esc(campo.description)}</small>` : ''}
                            ${logicHtml}
                            ${optionsHtml}
                        </div>
                    </div>
                `;
                container.append(row);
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
        $(this).next('.custom-file-label').addClass('selected').text(fileName || 'Seleccionar archivo...');
    });

    $('#formImportarExcel').on('submit', function (e) {
        e.preventDefault();
        const inputArchivo = this.querySelector('input[type="file"]');
        const archivo = inputArchivo && inputArchivo.files ? inputArchivo.files[0] : null;
        const progressBar = $('#upload-progress-bar');
        const progressWrapper = $('#progress-wrapper');
        const statusText = $('#progress-status');
        const btnSubmit = $('#btnSubirImport');
        const btnCancel = $('#btnCancelarImport');

        if (!archivo) {
            progressWrapper.removeClass('d-none');
            statusText.text('Selecciona un archivo Excel (.xlsx o .xls).').removeClass('text-primary text-success').addClass('text-danger');
            return;
        }

        const nombreLower = (archivo.name || '').toLowerCase();
        if (!nombreLower.endsWith('.xlsx') && !nombreLower.endsWith('.xls')) {
            progressWrapper.removeClass('d-none');
            statusText.text('Formato inválido. Solo se admiten archivos .xlsx o .xls.').removeClass('text-primary text-success').addClass('text-danger');
            return;
        }

        if (archivo.size > 5 * 1024 * 1024) {
            const mb = (archivo.size / (1024 * 1024)).toFixed(1);
            progressWrapper.removeClass('d-none');
            statusText.text(`El archivo supera el límite de 5 MB (${mb} MB).`).removeClass('text-primary text-success').addClass('text-danger');
            return;
        }

        const urlImportar = (window.ASIC_DATOS && window.ASIC_DATOS.url_importar_planilla_excel) || window.URL_IMPORTAR_EXCEL || '/planillas/importar/';
        const formData = new FormData(this);

        progressWrapper.removeClass('d-none');
        btnSubmit.prop('disabled', true).html('<i class="fas fa-spinner fa-spin mr-1"></i> Procesando...');
        btnCancel.prop('disabled', true);
        progressBar.css('width', '0%').text('0%').removeClass('bg-success bg-danger').addClass('bg-primary progress-bar-animated');
        statusText.text('Subiendo archivo...').removeClass('text-danger text-success').addClass('text-primary');

        $.ajax({
            xhr: function () {
                const xhr = new window.XMLHttpRequest();
                xhr.upload.addEventListener('progress', function (evt) {
                    if (evt.lengthComputable) {
                        const percentComplete = Math.round((evt.loaded / evt.total) * 100);
                        progressBar.css('width', percentComplete + '%').text(percentComplete + '%');
                        if (percentComplete === 100) statusText.text('Procesando datos... (Espere)');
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
                progressBar.removeClass('bg-primary progress-bar-animated').addClass('bg-success');
                statusText.text((res && res.msg) || 'Importación exitosa').removeClass('text-primary').addClass('text-success font-weight-bold');
                setTimeout(function () { location.reload(); }, 1200);
            },
            error: function (xhr) {
                progressBar.removeClass('bg-primary progress-bar-animated').addClass('bg-danger');
                const errorMsg = (xhr.responseJSON && xhr.responseJSON.msg) ? xhr.responseJSON.msg : 'Error de conexión o formato inválido';
                statusText.text('Error: ' + errorMsg).removeClass('text-primary').addClass('text-danger');
                btnSubmit.prop('disabled', false).html('<i class="fas fa-upload mr-2"></i> Reintentar');
                btnCancel.prop('disabled', false);
            },
        });
    });
});

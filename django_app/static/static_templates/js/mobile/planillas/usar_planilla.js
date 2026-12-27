jQuery(function ($) {
    'use strict';

    var nodo = document.getElementById('estructura-campos-data');
    if (!nodo) return;
    var rawEstructura = JSON.parse(nodo.textContent || '[]');
    var estructuraGuardada = typeof rawEstructura === 'string' ? JSON.parse(rawEstructura) : rawEstructura;

    var formRenderInstance = $('#render-wrap').formRender({
        formData: estructuraGuardada,
        dataType: 'json',
        i18n: { locale: 'es-ES', location: window.ASIC_DATOS && window.ASIC_DATOS.formbuilder_url },
    });

    if (window.ASICMotorPlanillas && typeof window.ASICMotorPlanillas.iniciarLogicaExcel === 'function') {
        window.ASICMotorPlanillas.iniciarLogicaExcel($('#render-wrap'), estructuraGuardada);
    }

    function notificar(tipo, titulo, msg) {
        if (typeof window.showToast === 'function') window.showToast(tipo, titulo, msg);
        else if (typeof window.avisar === 'function') window.avisar(msg || titulo, tipo === 'error' ? 'danger' : tipo);
        else alert(msg || titulo);
    }

    $('#btn-enviar-datos').on('click', function (e) {
        e.preventDefault();
        var formEl = document.getElementById('render-wrap');
        if ($(formEl).find('.is-invalid:visible').length > 0) {
            notificar('error', 'Revisa el formulario', 'Corrige los campos marcados en rojo antes de guardar.');
            return;
        }
        if (formEl && typeof formEl.checkValidity === 'function' && !formEl.checkValidity()) {
            formEl.reportValidity();
            return;
        }

        var raw = $(formEl).serializeArray();
        var datosDict = {};
        raw.forEach(function (x) {
            var n = x.name.replace('[]', '');
            if (Object.prototype.hasOwnProperty.call(datosDict, n)) {
                if (!Array.isArray(datosDict[n])) datosDict[n] = [datosDict[n]];
                datosDict[n].push(x.value);
            } else {
                datosDict[n] = x.value;
            }
        });

        var $btn = $(this);
        var htmlOrig = $btn.html();
        $btn.prop('disabled', true).html('<i class="fas fa-spinner fa-spin mr-1"></i> Guardando...');

        $.ajax({
            url: '',
            type: 'POST',
            headers: { 'X-Requested-With': 'XMLHttpRequest' },
            data: {
                planilla: window.ASIC_DATOS.seleccionada_id,
                guardar: 'true',
                datos_respuestas: JSON.stringify(datosDict),
                csrfmiddlewaretoken: window.ASIC_DATOS.csrf_token,
            },
            success: function (res) {
                if (res && res.status === 'ok') {
                    notificar('success', 'Listo', res.msg || 'Datos guardados correctamente.');
                    setTimeout(function () { window.location.reload(); }, 600);
                } else {
                    $btn.prop('disabled', false).html(htmlOrig);
                    notificar('error', 'No se pudo guardar', (res && res.msg) || 'Revise los datos ingresados.');
                }
            },
            error: function (xhr) {
                $btn.prop('disabled', false).html(htmlOrig);
                var msg = (xhr.responseJSON && xhr.responseJSON.msg) || 'No se pudieron guardar los datos.';
                notificar('error', 'Error de validación', msg);
            },
        });
    });
});

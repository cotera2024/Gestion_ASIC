function mostrarErrorValidacion($field, resultado) {
    var $parent = $field.closest('.col-md-6, .col-md-12');
    var $msg = $parent.find('.validacion-ve-msg');
    if ($msg.length === 0) {
        $msg = $('<div class="validacion-ve-msg text-danger small mt-1 font-weight-bold"></div>');
        $parent.append($msg);
    }
    if (!resultado.valido) {
        $msg.text('' + resultado.mensaje).show();
        $field.css('border-color', '#dc3545');
    } else {
        $msg.text('').hide();
        $field.css('border-color', '');
    }
}

$(document).ready(function() {
    const $container = $('#formset-container');
    const $totalForms = $('#id_form-TOTAL_FORMS');
    let fileStorage = {};

    $container.on('input', '.input-numeric', function() {
        let valor = this.value.replace(/[^0-9]/g, '');
        const maxLen = $(this).attr('maxlength');
        if (maxLen && valor.length > maxLen) {
            valor = valor.substring(0, maxLen);
        }
        this.value = valor;
    });

    $container.on('input', '.input-letters-only', function() {
        let valor = this.value.replace(/[^a-zA-ZáéíóúÁÉÍÓÚñÑüÜ\s]/g, '');
        const maxLen = $(this).attr('maxlength');
        if (maxLen && valor.length > maxLen) {
            valor = valor.substring(0, maxLen);
        }
        this.value = valor;
    });

    $container.on('change', '.select-tipo-doc', function() {
        const $card = $(this).closest('.detalle-categoria');
        const $numInput = $card.find('.input-doc-identidad');
        const tipo = $(this).val();

        mostrarErrorValidacion($numInput, { valido: true, mensaje: '' });
        if (tipo === 'cedula') {
            $numInput.attr('placeholder', 'Cédula (6 a 9 dígitos numéricos)').attr('maxlength', '9');
            $numInput.addClass('input-numeric');
            $numInput.val($numInput.val().replace(/[^0-9]/g, '').substring(0, 9));
        } else if (tipo === 'rif') {
            $numInput.attr('placeholder', 'Ej: V-12345678-0 o J-12345678-0').attr('maxlength', '12');
            $numInput.removeClass('input-numeric');
        } else if (tipo === 'pasaporte') {
            $numInput.attr('placeholder', '2 letras + 7 dígitos. Ej: AA1234567').attr('maxlength', '15');
            $numInput.removeClass('input-numeric');
        } else {
            $numInput.attr('placeholder', 'Cédula, RIF o Pasaporte').attr('maxlength', '20');
        }
    });

    $container.on('input blur', '.input-doc-identidad', function() {
        const $input = $(this);
        const valor = $input.val();

        if (!valor || !valor.trim()) {
            mostrarErrorValidacion($input, { valido: true, mensaje: '' });
            return;
        }

        const $card = $input.closest('.detalle-categoria');
        const $tipoSelect = $card.find('.select-tipo-doc');
        const tipo = $tipoSelect.val();
        var resultado = { valido: true, mensaje: '' };
        if (tipo === 'rif') {
            resultado = validarRIF(valor);
        } else if (tipo === 'pasaporte') {
            resultado = validarPasaporte(valor);
        }

        mostrarErrorValidacion($input, resultado);
    });

    $container.on('change', 'input[name*="fecha_inicio"], input[name*="fecha_fin"]', function() {
        const $card = $(this).closest('.detalle-categoria');
        const categoria = $(this).closest('.formset-form').find('.category-selector').val();
        if (categoria !== 'experiencia') return;
        const $fechaIni = $card.find('input[name*="fecha_inicio"]');
        const $fechaFin = $card.find('input[name*="fecha_fin"]');
        if ($fechaIni.val() && $fechaFin.val()) {
            var resFechas = validarRangoFechas($fechaIni.val(), $fechaFin.val());
            mostrarErrorValidacion($fechaFin, resFechas);
        }
    });

    $container.on('input blur', 'input[name*="numero_inscripcion"]', function() {
        const categoria = $(this).closest('.formset-form').find('.category-selector').val();
        if (categoria !== 'situacion_militar') return;
        var valor = $(this).val();
        if (valor && valor.trim()) {
            var resMil = validarNumeroMilitar(valor);
            mostrarErrorValidacion($(this), resMil);
        } else {
            mostrarErrorValidacion($(this), { valido: true, mensaje: '' });
        }
    });

    $container.on('change input', '.phone-prefix, .phone-number', function() {
        const $wrapper = $(this).closest('.phone-wrapper-js');
        const prefix = $wrapper.find('.phone-prefix').val();
        const number = $wrapper.find('.phone-number').val();
        const $hiddenInput = $wrapper.find('input[type="hidden"]');

        if ($hiddenInput.length > 0) {
             $hiddenInput.val(prefix && number ? prefix + number : '');
        }
    });

    $container.on('change', '.toggle-parentesco-trigger', function() {
        const $row = $(this).closest('.row');
        const isOtro = $(this).val() === 'otro';
        $row.find('.input-parentesco-otro').prop('disabled', !isOtro);
        if(!isOtro) $row.find('.input-parentesco-otro').val('');
    });

    $container.on('change', '.toggle-banco-trigger', function() {
        const $row = $(this).closest('.row');
        const isOtro = $(this).val() === 'otro';
        $row.find('.input-banco-otro').prop('disabled', !isOtro);
        if(!isOtro) $row.find('.input-banco-otro').val('');
    });

    $container.on('change', '.toggle-detalles-formales-trigger', function() {
        const $box = $(this).closest('.detalle-categoria');
        if ($(this).is(':checked')) {
            $box.find('.campo-detalle-formal-js').slideDown(200);
        } else {
            $box.find('.campo-detalle-formal-js').slideUp(200);
        }
    });

    $container.on('change', '.select-tipo-bioseguridad-js', function() {
        const $box = $(this).closest('.detalle-categoria');
        if ($(this).val() === 'otro') {
            $box.find('.campo-especificar-bioseguridad-js').slideDown(200);
        } else {
            $box.find('.campo-especificar-bioseguridad-js').slideUp(200);
        }
    });

    function cargarSubformAjax($card, categoria) {
        const prefix = $card.attr('data-prefix');
        const $subContainer = $card.find('.subform-container');

        if (!categoria) {
            $subContainer.html('<div class="text-muted text-center py-3">Seleccione una categoría.</div>');
            return;
        }

        $subContainer.html('<div class="text-center py-3"><i class="fas fa-spinner fa-spin"></i> Cargando...</div>');

        $.ajax({
            url: window.URL_CARGAR_SUBFORM,
            data: { 'categoria': categoria, 'prefix': prefix },
            success: function(data) {
                if(data.html) {
                    $subContainer.html(data.html);

                    $subContainer.find('.select-tipo-doc').trigger('change');
                    $subContainer.find('.toggle-detalles-formales-trigger').trigger('change');
                    $subContainer.find('.select-tipo-bioseguridad-js').trigger('change');
                } else {
                    $subContainer.html('<div class="alert alert-warning">Sin campos.</div>');
                }
            }
        });
    }

    $container.on('change', '.category-selector', function() {
        cargarSubformAjax($(this).closest('.formset-form'), $(this).val());
    });

    function getFormPrefix($element) { return $element.closest('.formset-form').data('prefix'); }
    $container.on('click', '.btn-trigger-upload', function() { $(this).siblings('.temp-file-input').trigger('click'); });
    $container.on('change', '.temp-file-input', function(e) {
        const prefix = getFormPrefix($(this));
        const files = e.target.files;
        if (files.length === 0) return;
        if (!fileStorage[prefix]) fileStorage[prefix] = [];
        Array.from(files).forEach(file => {
            const fileId = Date.now() + Math.random().toString(36).substr(2, 9);
            fileStorage[prefix].push({ id: fileId, fileObj: file, customName: file.name });
            renderRow($(this).closest('.file-manager-container'), fileId, file.name);
        });
        $(this).val('');
    });
    function renderRow($container, fileId, fileName) {
        const $list = $container.find('.file-list-visual');
        $list.append(`
            <div class="file-row" data-id="${fileId}">
                <i class="fas fa-file-image file-icon"></i>
                <span class="file-name-display">${fileName}</span>
                <input type="text" class="form-control form-control-sm file-name-input" value="${fileName}">
                <button type="button" class="btn-icon btn-edit"><i class="fas fa-pen"></i></button>
                <button type="button" class="btn-icon btn-confirm"><i class="fas fa-check"></i></button>
                <button type="button" class="btn-icon btn-remove"><i class="fas fa-times"></i></button>
            </div>`);
    }
    $container.on('click', '.btn-edit', function() {
        const $row = $(this).closest('.file-row');
        $row.find('.file-name-display').hide();
        $row.find('.file-name-input').show().focus().select();
        $(this).hide(); $row.find('.btn-confirm').show();
    });
    $container.on('click', '.btn-confirm', function() {
        const $row = $(this).closest('.file-row');
        const newName = $row.find('.file-name-input').val();
        const fileId = $row.data('id');
        const prefix = getFormPrefix($(this));
        const fileIndex = fileStorage[prefix].findIndex(f => f.id === fileId);
        if (fileIndex > -1) {
            const oldExt = fileStorage[prefix][fileIndex].fileObj.name.split('.').pop();
            let finalName = newName;
            if (!finalName.toLowerCase().endsWith('.' + oldExt.toLowerCase())) finalName += '.' + oldExt;
            fileStorage[prefix][fileIndex].customName = finalName;
            $row.find('.file-name-display').text(finalName).show();
            $row.find('.file-name-input').hide();
            $(this).hide(); $row.find('.btn-edit').show();
        }
    });
    $container.on('click', '.btn-remove', function() {
        const $row = $(this).closest('.file-row');
        const fileId = $row.data('id');
        const prefix = getFormPrefix($(this));
        fileStorage[prefix] = fileStorage[prefix].filter(f => f.id !== fileId);
        $row.remove();
    });

    $('#expedientes-formset').on('submit', function(e) {

        var hayErrores = false;
        var $primerError = null;
        $container.find('.formset-form').each(function() {
            const $card = $(this);
            const categoria = $card.find('.category-selector').val();

            if (categoria === 'documentos_identidad') {
                const $tipoSelect = $card.find('.select-tipo-doc');
                const $numInput = $card.find('.input-doc-identidad');
                const tipo = $tipoSelect.val();
                const valor = ($numInput.val() || '').trim();
                if (valor) {
                    var resultado = { valido: true, mensaje: '' };
                    if (tipo === 'rif') {
                        resultado = validarRIF(valor);
                    } else if (tipo === 'pasaporte') {
                        resultado = validarPasaporte(valor);
                    }
                    mostrarErrorValidacion($numInput, resultado);
                    if (!resultado.valido) {
                        hayErrores = true;
                        if (!$primerError) $primerError = $numInput;
                    }
                }
            }

            if (categoria === 'situacion_militar') {
                const $numMilitar = $card.find('.input-numeric[name*="numero_inscripcion"]');
                if ($numMilitar.length && $numMilitar.val() && $numMilitar.val().trim()) {
                    var resMil = validarNumeroMilitar($numMilitar.val());
                    mostrarErrorValidacion($numMilitar, resMil);
                    if (!resMil.valido) {
                        hayErrores = true;
                        if (!$primerError) $primerError = $numMilitar;
                    }
                }
            }

            if (categoria === 'experiencia') {
                const $fechaIni = $card.find('input[name*="fecha_inicio"]');
                const $fechaFin = $card.find('input[name*="fecha_fin"]');
                if ($fechaIni.length && $fechaFin.length && $fechaIni.val() && $fechaFin.val()) {
                    var resFechas = validarRangoFechas($fechaIni.val(), $fechaFin.val());
                    mostrarErrorValidacion($fechaFin, resFechas);
                    if (!resFechas.valido) {
                        hayErrores = true;
                        if (!$primerError) $primerError = $fechaFin;
                    }
                }
            }
        });
        if (hayErrores) {
            e.preventDefault();

            if ($primerError && $primerError.length) {
                $('html, body').animate({
                    scrollTop: $primerError.offset().top - 100
                }, 300);
                $primerError.focus();
            }
            return false;
        }

        $container.find('.formset-form').each(function() {
            const prefix = $(this).data('prefix');
            if (fileStorage[prefix] && fileStorage[prefix].length > 0) {
                const dataTransfer = new DataTransfer();
                fileStorage[prefix].forEach(item => {
                    const renamedFile = new File([item.fileObj], item.customName, { type: item.fileObj.type });
                    dataTransfer.items.add(renamedFile);
                });
                $(this).find('.final-input-storage')[0].files = dataTransfer.files;
            }
        });
        return true;
    });

    $container.on('click', '.btn-toggle-nota', function() { $(this).closest('.row').find('.anotacion-container').slideToggle(); });
    $('#add-form').click(function() {
        const formCount = parseInt($totalForms.val());
        const newFormHtml = $('#empty-form').html().replace(/__prefix__/g, formCount);
        $container.append(newFormHtml);
        $totalForms.val(formCount + 1);
        fileStorage[`form-${formCount}`] = [];
    });
    $container.on('click', '.remove-form', function() {
        if ($container.find('.formset-form').length > 1) {
            const $card = $(this).closest('.formset-form');
            if(fileStorage[$card.data('prefix')]) delete fileStorage[$card.data('prefix')];
            $card.remove();
        } else {
            alert("Debe mantener al menos un formulario.");
        }
    });

    $(document).on('change', '.input-file-nuevo-soporte, .custom-file-input', function () {
        const files = this.files;
        const $label = $(this).siblings('.custom-file-label');
        const $wrap = $(this).closest('.modern-file-widget-wrap, .form-group, .file-field-wrapper-js');
        const $previewCard = $wrap.find('.live-file-preview-card');

        if (files && files.length > 0) {
            const file = files[0];
            const sizeKb = Math.max(1, Math.round(file.size / 1024));
            const sizeStr = sizeKb >= 1024 ? (sizeKb / 1024).toFixed(1) + ' MB' : sizeKb + ' KB';

            if (files.length > 1) {
                $label.text(files.length + ' archivos seleccionados (' + sizeStr + ')');
            } else {
                $label.text('' + file.name + ' (' + sizeStr + ')');
            }

            if ($previewCard.length) {
                $previewCard.find('.live-file-name').text(file.name).attr('title', file.name);
                $previewCard.find('.live-file-size').text(sizeStr);

                const $imgPreview = $previewCard.find('.live-img-preview');
                const $defaultIcon = $previewCard.find('.default-icon');

                if (file.type.startsWith('image/')) {
                    const reader = new FileReader();
                    reader.onload = function (e) {
                        $imgPreview.attr('src', e.target.result).show();
                        $defaultIcon.hide();
                    };
                    reader.readAsDataURL(file);
                } else {
                    $imgPreview.hide();
                    $defaultIcon.show();
                    if (file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')) {
                        $defaultIcon.attr('class', 'fas fa-file-pdf text-danger fa-lg default-icon');
                    } else {
                        $defaultIcon.attr('class', 'fas fa-file-alt text-primary fa-lg default-icon');
                    }
                }
                $previewCard.css('display', 'flex').hide().fadeIn(150);
            }
        } else {
            $label.text('Seleccionar archivo...');
            if ($previewCard.length) {
                $previewCard.hide();
            }
        }
    });

    $(document).on('click', '.btn-clear-live-file', function (e) {
        e.preventDefault();
        const $card = $(this).closest('.live-file-preview-card');
        const $wrap = $(this).closest('.modern-file-widget-wrap, .form-group, .file-field-wrapper-js');
        const $input = $wrap.find('input[type="file"]');
        const $label = $wrap.find('.custom-file-label');

        $input.val('');
        $card.hide();
        $label.text('Seleccionar archivo...');
    });
});

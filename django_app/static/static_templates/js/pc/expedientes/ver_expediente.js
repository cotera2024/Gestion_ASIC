document.addEventListener('DOMContentLoaded', function () {

    const $btnMosaico = $('#btnViewMosaico');
    const $btnCategoria = $('#btnViewCategoria');
    const $vistaMosaico = $('#contenedorVistaMosaico');
    const $vistaCategoria = $('#contenedorVistaCategoria');

    function aplicarModoVista(modo) {
        if (modo === 'categoria') {
            $btnMosaico.removeClass('active');
            $btnCategoria.addClass('active');
            $vistaMosaico.hide();
            $vistaCategoria.fadeIn(150);
            localStorage.setItem('asic_expediente_view_mode', 'categoria');
        } else {

            $btnCategoria.removeClass('active');
            $btnMosaico.addClass('active');
            $vistaCategoria.hide();
            $vistaMosaico.fadeIn(150);
            localStorage.setItem('asic_expediente_view_mode', 'mosaico');
        }
    }

    $btnMosaico.on('click', function () {
        aplicarModoVista('mosaico');
    });

    $btnCategoria.on('click', function () {
        aplicarModoVista('categoria');
    });

    const modoGuardado = localStorage.getItem('asic_expediente_view_mode') || 'mosaico';
    aplicarModoVista(modoGuardado);

    $('.modal-expediente-dedicado, #modalLightboxImage, #modalDescarga, #modalEliminarExpediente, #modalExportarExpedienteIndividual, #modalExportarDossierCompleto').appendTo('body');

    $(document).on('click', '.btn-abrir-expediente', function (e) {

        if ($(e.target).closest('.btn-cube-delete, .btn-eliminar-trigger, .btn-cube-export, .btn-exportar-single-trigger, a').length) {
            return;
        }

        e.preventDefault();
        const expId = $(this).data('id') || $(this).closest('.btn-abrir-expediente').data('id');
        if (expId) {
            const $modal = $('#modalDedicado_' + expId);
            if ($modal.length) {

                if ($modal.parent()[0] !== document.body) {
                    $modal.appendTo('body');
                }
                $modal.modal('show');
            }
        }
    });

    $(document).on('click', '.btn-exportar-single-trigger', function (e) {
        e.preventDefault();
        e.stopPropagation();

        const expId = $(this).data('id') || '';
        const titulo = $(this).data('titulo') || 'Documento';
        const cat = $(this).data('cat') || 'Expediente';
        const urlPdf = $(this).data('url-pdf') || '#';
        const urlZip = $(this).data('url-zip') || '#';
        const urlPrint = $(this).data('url-print') || '#';
        const mailSubject = $(this).data('mail-subject') || '';
        const mailBody = $(this).data('mail-body') || '';
        const urlCorreo = $(this).data('url-correo') || '#';

        $('#modalExportarIndividualTitulo').text(titulo);
        $('#modalExportarIndividualSubtitulo').text(cat);
        $('#btnExportarIndividualPdf').attr('href', urlPdf);
        $('#btnExportarIndividualZip').attr('href', urlZip);
        $('#btnExportarIndividualPrint').attr('href', urlPrint);

        const sep = urlCorreo.includes('?') ? '&' : '?';
        const urlAsic = urlCorreo + sep
            + 'asunto=' + encodeURIComponent(mailSubject)
            + '&mensaje=' + encodeURIComponent(mailBody)
            + (expId ? '&expediente_id=' + encodeURIComponent(expId) : '');

        $('#btnExportarIndividualMailAsic').attr('href', urlAsic);
        $('#modalExportarExpedienteIndividual').modal('show');
    });

    $(document).on('click', '.btn-export-descarga', function () {
        const $btn = $(this);
        if ($btn.data('descargando')) return false;
        const origHtml = $btn.html();
        $btn.data('descargando', true).addClass('disabled').html('<i class="fas fa-spinner fa-spin mr-1"></i> Generando...');
        setTimeout(() => {
            $btn.data('descargando', false).removeClass('disabled').html(origHtml);
        }, 2600);
    });

    $(document).on('click', '.btn-eliminar-trigger', function (e) {
        e.preventDefault();
        e.stopPropagation();
        e.stopImmediatePropagation();

        const deleteUrl = $(this).data('url');
        if (!deleteUrl) return;

        if (typeof Swal !== 'undefined') {
            Swal.fire({
                title: '¿Eliminar este Expediente?',
                text: 'Esta acción borrará permanentemente este documento y todos sus archivos o imágenes asociadas.',
                icon: 'warning',
                iconColor: '#f59e0b',
                background: '#ffffff',
                showCancelButton: true,
                confirmButtonColor: '#ef4444',
                cancelButtonColor: '#64748b',
                confirmButtonText: '<i class="fas fa-trash-alt mr-1"></i> Sí, eliminar',
                cancelButtonText: 'Cancelar',
                reverseButtons: true,
                focusCancel: true,
                customClass: {
                    popup: 'swal2-modal-rounded'
                }
            }).then((result) => {
                if (result.isConfirmed) {
                    const form = document.createElement('form');
                    form.method = 'POST';
                    form.action = deleteUrl;

                    const csrfInput = document.createElement('input');
                    csrfInput.type = 'hidden';
                    csrfInput.name = 'csrfmiddlewaretoken';
                    csrfInput.value = window.CSRF_TOKEN || $('[name=csrfmiddlewaretoken]').val() || '';
                    form.appendChild(csrfInput);

                    document.body.appendChild(form);
                    form.submit();
                }
            });
        } else {
            const $modalEliminar = $('#modalEliminarExpediente');
            if ($modalEliminar.parent()[0] !== document.body) {
                $modalEliminar.appendTo('body');
            }
            $('#formEliminarExpediente').attr('action', deleteUrl);
            $modalEliminar.modal('show');
        }
    });

    const filtroInput = document.getElementById('filtroExpedientesInput');
    if (filtroInput) {
        filtroInput.addEventListener('input', function () {
            const query = this.value.trim().toLowerCase();
            const wrappers = document.querySelectorAll('.cube-filterable');

            wrappers.forEach(wrapper => {
                const searchData = wrapper.getAttribute('data-search') || '';
                if (!query || searchData.includes(query)) {
                    wrapper.style.display = '';
                } else {
                    wrapper.style.display = 'none';
                }
            });

            document.querySelectorAll('.categoria-section').forEach(section => {
                const visibleCubes = section.querySelectorAll('.cube-filterable:not([style*="display: none"])');
                if (visibleCubes.length === 0 && query !== '') {
                    section.style.display = 'none';
                } else {
                    section.style.display = '';
                }
            });
        });
    }

    $(document).on('click', '.btn-descarga-reactor', function (e) {
        e.preventDefault();
        e.stopPropagation();

        const urlDescarga = $(this).attr('href');
        const nombreDoc = $(this).data('nombre') || 'archivo';

        if (!urlDescarga || urlDescarga === '#') return;

        $('#nombreArchivoDescarga').text(nombreDoc);
        $('#modalDescarga').modal('show');

        fetch(urlDescarga)
            .then(res => {
                if (!res.ok) throw new Error('Error al descargar archivo.');
                return res.blob();
            })
            .then(blob => {
                const blobUrl = window.URL.createObjectURL(blob);
                const link = document.createElement('a');
                link.href = blobUrl;
                link.download = nombreDoc;
                link.style.display = 'none';
                document.body.appendChild(link);
                link.click();

                setTimeout(() => {
                    document.body.removeChild(link);
                    window.URL.revokeObjectURL(blobUrl);
                }, 1000);

                setTimeout(() => {
                    $('#modalDescarga').modal('hide');
                    if (typeof Swal !== 'undefined') {
                        Swal.fire({
                            toast: true,
                            position: 'top-end',
                            icon: 'success',
                            title: '¡Descarga completada!',
                            text: `"${nombreDoc}" guardado en tu equipo.`,
                            timer: 2500,
                            timerProgressBar: true,
                            showConfirmButton: false
                        });
                    }
                }, 600);
            })
            .catch(err => {
                $('#modalDescarga').modal('hide');

                const link = document.createElement('a');
                link.href = urlDescarga;
                link.download = nombreDoc;
                link.target = '_blank';
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
            });
    });

    $(document).on('click', '.btn-zoom-lightbox', function (e) {
        e.preventDefault();
        e.stopPropagation();

        const urlImg = $(this).data('url');
        const tituloImg = $(this).data('titulo') || 'Vista de Imagen';
        const nombreImg = $(this).data('nombre') || $(this).closest('.soporte-card-imagen').find('.soporte-nombre-archivo').text().trim() || 'imagen.jpg';

        $('#lightboxTitle').text(tituloImg);
        $('#lightboxImg').attr('src', urlImg);
        $('#btnLightboxDownload').attr('href', urlImg).attr('data-nombre', nombreImg);
        $('#modalLightboxImage').modal('show');
    });

    $(document).on('click', '.btn-toggle-editar', function (e) {
        e.preventDefault();
        const expId = $(this).data('id');
        const $vistaDetalle = $('#vistaDetalle_' + expId);
        const $vistaEdicion = $('#vistaEdicion_' + expId);
        const $footerLectura = $('#footerLectura_' + expId);
        const $footerEdicion = $('#footerEdicion_' + expId);
        const $btnText = $(this).find('.btn-text');
        const $btnIcon = $(this).find('i');

        if ($vistaEdicion.is(':visible')) {

            $vistaEdicion.hide();
            $vistaDetalle.fadeIn(150);
            $footerEdicion.hide();
            $footerLectura.show();
            $btnText.text('Editar');
            $btnIcon.removeClass('fa-eye').addClass('fa-edit');
            $(this).removeClass('btn-outline-secondary').addClass('btn-outline-primary');
        } else {

            $vistaDetalle.hide();
            $vistaEdicion.fadeIn(150);
            $footerLectura.hide();
            $footerEdicion.show();
            $btnText.text('Ver Detalle');
            $btnIcon.removeClass('fa-edit').addClass('fa-eye');
            $(this).removeClass('btn-outline-primary').addClass('btn-outline-secondary');

            $vistaEdicion.find('.select-tipo-doc').trigger('change');
            $vistaEdicion.find('.toggle-detalles-formales-trigger').trigger('change');
            $vistaEdicion.find('.select-tipo-bioseguridad-js').trigger('change');
        }
    });

    $(document).on('click', '.btn-cancelar-edicion', function (e) {
        e.preventDefault();
        const expId = $(this).data('id');
        const $vistaDetalle = $('#vistaDetalle_' + expId);
        const $vistaEdicion = $('#vistaEdicion_' + expId);
        const $footerLectura = $('#footerLectura_' + expId);
        const $footerEdicion = $('#footerEdicion_' + expId);
        const $toggleBtn = $('#btnToggleEdit_' + expId);

        $vistaEdicion.hide();
        $vistaDetalle.fadeIn(150);
        $footerEdicion.hide();
        $footerLectura.show();
        if ($toggleBtn.length) {
            $toggleBtn.find('.btn-text').text('Editar');
            $toggleBtn.find('i').removeClass('fa-eye').addClass('fa-edit');
            $toggleBtn.removeClass('btn-outline-secondary').addClass('btn-outline-primary');
        }
    });

    $(document).on('change', '.toggle-detalles-formales-trigger', function() {
        const $form = $(this).closest('form, .detalle-categoria');
        if ($(this).is(':checked')) {
            $form.find('.campo-detalle-formal-js').slideDown(200);
        } else {
            $form.find('.campo-detalle-formal-js').slideUp(200);
        }
    });

    $(document).on('change', '.select-tipo-bioseguridad-js', function() {
        const $form = $(this).closest('form, .detalle-categoria');
        if ($(this).val() === 'otro') {
            $form.find('.campo-especificar-bioseguridad-js').slideDown(200);
        } else {
            $form.find('.campo-especificar-bioseguridad-js').slideUp(200);
        }
    });

    $(document).on('click', '.btn-toggle-clear-file', function (e) {
        e.preventDefault();
        const cbId = $(this).data('checkbox');
        const $cb = $('#' + cbId);
        const $card = $(this).closest('.existing-file-card');
        const $badge = $card.find('.badge-status-adjunto');
        const isChecked = $cb.prop('checked');

        $cb.prop('checked', !isChecked);
        if (!isChecked) {

            $card.css({
                'background-color': '#fef2f2',
                'border-color': '#f87171'
            });
            $card.find('.file-name-text').css('text-decoration', 'line-through').addClass('text-danger');
            $badge.removeClass('badge-success').addClass('badge-danger').html('<i class="fas fa-exclamation-triangle mr-1"></i> Se eliminará al guardar');
            $(this).removeClass('btn-outline-danger').addClass('btn-secondary').html('<i class="fas fa-undo mr-1"></i> Deshacer');
        } else {

            $card.css({
                'background-color': '#ffffff',
                'border-color': '#cbd5e1'
            });
            $card.find('.file-name-text').css('text-decoration', 'none').removeClass('text-danger');
            $badge.removeClass('badge-danger').addClass('badge-success').html('<i class="fas fa-check mr-1"></i> Adjunto');
            $(this).removeClass('btn-secondary').addClass('btn-outline-danger').html('<i class="fas fa-trash-alt mr-1"></i> Quitar');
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

    $(document).on('click', '.btn-renombrar-soporte-directo', function (e) {
        e.preventDefault();
        e.stopPropagation();

        const soporteId = $(this).data('id');
        const nombreActual = $(this).data('nombre') || '';

        const aplicarNuevoNombre = function (nuevoNombre) {
            nuevoNombre = (nuevoNombre || '').trim();
            if (!nuevoNombre || nuevoNombre === nombreActual) return;

            $.ajax({
                url: '/expediente/soporte/' + soporteId + '/renombrar/',
                type: 'POST',
                data: {
                    'nuevo_nombre': nuevoNombre,
                    'csrfmiddlewaretoken': window.CSRF_TOKEN || $('[name=csrfmiddlewaretoken]').val() || ''
                },
                success: function (res) {
                    const finalNombre = res.nuevo_nombre || nuevoNombre;
                    $('#labelImg_' + soporteId).text(finalNombre);
                    $('#labelDoc_' + soporteId).text(finalNombre);
                    $('.btn-renombrar-soporte-directo[data-id="' + soporteId + '"]').data('nombre', finalNombre);
                    const $input = $('#inputNombreSoporte_' + soporteId);
                    if ($input.length) {
                        $input.val(finalNombre).data('original', finalNombre);
                    }

                    if (typeof Swal !== 'undefined') {
                        Swal.fire({
                            toast: true,
                            position: 'top-end',
                            icon: 'success',
                            title: '¡Soporte Renombrado!',
                            text: 'Ahora se identifica como "' + finalNombre + '".',
                            timer: 2500,
                            timerProgressBar: true,
                            showConfirmButton: false
                        });
                    } else if (window.showToast) {
                        window.showToast('success', '¡Renombrado!', 'Soporte actualizado a "' + finalNombre + '".');
                    }
                },
                error: function (xhr) {
                    const errMsg = (xhr.responseJSON && xhr.responseJSON.error) ? xhr.responseJSON.error : 'Error al renombrar soporte.';
                    if (typeof Swal !== 'undefined') {
                        Swal.fire({
                            toast: true,
                            position: 'top-end',
                            icon: 'error',
                            title: 'Error',
                            text: errMsg,
                            timer: 3500,
                            timerProgressBar: true,
                            showConfirmButton: false
                        });
                    } else {
                        alert(errMsg);
                    }
                }
            });
        };

        if (typeof Swal !== 'undefined') {
            Swal.fire({
                title: 'Renombrar Soporte Digital',
                text: 'Ingrese el nuevo nombre para este archivo:',
                input: 'text',
                inputValue: nombreActual,
                icon: 'question',
                showCancelButton: true,
                confirmButtonColor: '#2563eb',
                cancelButtonColor: '#64748b',
                confirmButtonText: '<i class="fas fa-check mr-1"></i> Guardar Nombre',
                cancelButtonText: 'Cancelar',
                inputValidator: (value) => {
                    if (!value || !value.trim()) {
                        return 'El nombre del soporte no puede estar vacío.';
                    }
                }
            }).then((result) => {
                if (result.isConfirmed) {
                    aplicarNuevoNombre(result.value);
                }
            });
        } else {
            window.asicPrompt('Ingrese el nuevo nombre para este soporte:', nombreActual, { titulo: 'Renombrar Soporte' }).then((promptVal) => {
                if (promptVal !== null) {
                    aplicarNuevoNombre(promptVal);
                }
            });
        }
    });

    function ejecutarRenombrarSoporte($btn) {
        const soporteId = $btn.data('id');
        const $input = $('#inputNombreSoporte_' + soporteId);
        const nuevoNombre = $input.val().trim();
        const originalNombre = $input.data('original');

        if (!nuevoNombre) {
            if (window.showToast) {
                window.showToast('warning', 'Nombre requerido', 'El nombre del soporte no puede estar vacío.', 2500);
            } else if (typeof Swal !== 'undefined') {
                Swal.fire({
                    toast: true,
                    position: 'top-end',
                    icon: 'warning',
                    title: 'Nombre requerido',
                    text: 'El nombre del soporte no puede estar vacío.',
                    timer: 2500,
                    timerProgressBar: true,
                    showConfirmButton: false
                });
            }
            $input.val(originalNombre);
            return;
        }

        if (nuevoNombre === originalNombre) {
            return;
        }

        const originalBtnHtml = $btn.html();
        $btn.prop('disabled', true).html('<i class="fas fa-spinner fa-spin"></i>');

        $.ajax({
            url: '/expediente/soporte/' + soporteId + '/renombrar/',
            type: 'POST',
            data: {
                'nuevo_nombre': nuevoNombre,
                'csrfmiddlewaretoken': window.CSRF_TOKEN || $('[name=csrfmiddlewaretoken]').val() || ''
            },
            success: function (res) {
                $btn.prop('disabled', false).html('<i class="fas fa-check text-success"></i>');
                $input.data('original', res.nuevo_nombre || nuevoNombre);
                setTimeout(() => {
                    $btn.html(originalBtnHtml);
                }, 1800);

                if (window.showToast) {
                    window.showToast('success', '¡Nombre Actualizado!', 'El soporte ahora se identifica como "' + (res.nuevo_nombre || nuevoNombre) + '".', 2500);
                } else if (typeof Swal !== 'undefined') {
                    Swal.fire({
                        toast: true,
                        position: 'top-end',
                        icon: 'success',
                        title: '¡Nombre Actualizado!',
                        text: 'El soporte ahora se identifica como "' + (res.nuevo_nombre || nuevoNombre) + '".',
                        timer: 2500,
                        timerProgressBar: true,
                        showConfirmButton: false
                    });
                }
            },
            error: function (xhr) {
                $btn.prop('disabled', false).html(originalBtnHtml);
                const errMsg = (xhr.responseJSON && xhr.responseJSON.error) ? xhr.responseJSON.error : 'Error al renombrar soporte.';
                if (window.showToast) {
                    window.showToast('error', 'No se pudo renombrar', errMsg, 3500);
                } else if (typeof Swal !== 'undefined') {
                    Swal.fire({
                        toast: true,
                        position: 'top-end',
                        icon: 'error',
                        title: 'No se pudo renombrar',
                        text: errMsg,
                        timer: 3500,
                        timerProgressBar: true,
                        showConfirmButton: false
                    });
                } else {
                    alert(errMsg);
                }
                $input.val(originalNombre);
            }
        });
    }

    $(document).on('click', '.btn-guardar-nombre-soporte', function (e) {
        e.preventDefault();
        ejecutarRenombrarSoporte($(this));
    });

    $(document).on('keypress', '.input-nombre-soporte', function (e) {
        if (e.which === 13) {
            e.preventDefault();
            const soporteId = $(this).data('id');
            const $btn = $('.btn-guardar-nombre-soporte[data-id="' + soporteId + '"]');
            ejecutarRenombrarSoporte($btn);
        }
    });

    $(document).on('click', '.btn-eliminar-soporte-ajax', function (e) {
        e.preventDefault();
        const soporteId = $(this).data('id');
        const nombreSoporte = $(this).data('nombre') || 'este soporte';
        const $row = $('#soporteRow_' + soporteId);

        const procederEliminar = () => {
            $.ajax({
                url: '/expediente/soporte/' + soporteId + '/eliminar/',
                type: 'POST',
                data: {
                    'csrfmiddlewaretoken': window.CSRF_TOKEN || $('[name=csrfmiddlewaretoken]').val() || ''
                },
                success: function (res) {
                    $row.fadeOut(300, function () {
                        $(this).remove();
                    });
                    if (window.showToast) {
                        window.showToast('success', '¡Soporte Eliminado!', 'El soporte fue eliminado permanentemente.', 2500);
                    } else if (typeof Swal !== 'undefined') {
                        Swal.fire({
                            toast: true,
                            position: 'top-end',
                            icon: 'success',
                            title: '¡Soporte Eliminado!',
                            text: 'El soporte fue eliminado permanentemente.',
                            timer: 2500,
                            timerProgressBar: true,
                            showConfirmButton: false
                        });
                    }
                },
                error: function (xhr) {
                    const errMsg = (xhr.responseJSON && xhr.responseJSON.error) ? xhr.responseJSON.error : 'Error al eliminar el soporte.';
                    if (window.showToast) {
                        window.showToast('error', 'Error al eliminar', errMsg, 3500);
                    } else if (typeof Swal !== 'undefined') {
                        Swal.fire({
                            toast: true,
                            position: 'top-end',
                            icon: 'error',
                            title: 'Error al eliminar',
                            text: errMsg,
                            timer: 3500,
                            timerProgressBar: true,
                            showConfirmButton: false
                        });
                    } else {
                        alert(errMsg);
                    }
                }
            });
        };

        if (typeof Swal !== 'undefined') {
            Swal.fire({
                title: '¿Eliminar este soporte?',
                html: `Se borrará el archivo <strong>"${nombreSoporte}"</strong> permanentemente.`,
                icon: 'warning',
                showCancelButton: true,
                confirmButtonColor: '#ef4444',
                cancelButtonColor: '#64748b',
                confirmButtonText: '<i class="fas fa-trash-alt mr-1"></i> Sí, eliminar',
                cancelButtonText: 'Cancelar',
                customClass: {
                    popup: 'swal2-modal-rounded'
                }
            }).then((result) => {
                if (result.isConfirmed) {
                    procederEliminar();
                }
            });
        } else {
            window.asicConfirm(`¿Está seguro de eliminar el archivo "${nombreSoporte}"?`, { titulo: 'Eliminar Soporte' }).then((ok) => {
                if (ok) procederEliminar();
            });
        }
    });

    $(document).on('change', '.toggle-banco-trigger', function () {
        const $form = $(this).closest('form');
        const $inputOtro = $form.find('.input-banco-otro');
        if ($(this).val() === 'otro') {
            $inputOtro.prop('disabled', false).focus();
        } else {
            $inputOtro.prop('disabled', true).val('');
        }
    });

    $(document).on('change', '.toggle-parentesco-trigger', function () {
        const $form = $(this).closest('form');
        const $inputOtro = $form.find('.input-parentesco-otro');
        if ($(this).val() === 'otro') {
            $inputOtro.prop('disabled', false).focus();
        } else {
            $inputOtro.prop('disabled', true).val('');
        }
    });

    $('.modal-expediente-dedicado').on('hidden.bs.modal', function () {
        const $modal = $(this);
        const expId = $modal.attr('id').replace('modalDedicado_', '');
        const $vistaDetalle = $('#vistaDetalle_' + expId);
        const $vistaEdicion = $('#vistaEdicion_' + expId);
        const $footerLectura = $('#footerLectura_' + expId);
        const $footerEdicion = $('#footerEdicion_' + expId);
        const $toggleBtn = $('#btnToggleEdit_' + expId);

        $vistaEdicion.hide();
        $vistaDetalle.show();
        $footerEdicion.hide();
        $footerLectura.show();
        if ($toggleBtn.length) {
            $toggleBtn.find('.btn-text').text('Editar');
            $toggleBtn.find('i').removeClass('fa-eye').addClass('fa-edit');
            $toggleBtn.removeClass('btn-outline-secondary').addClass('btn-outline-primary');
        }
    });

    function mostrarErrorValidacion($field, resultado) {
        var $parent = $field.closest('.col-md-6, .col-12, .mb-2, .mb-3, .form-group');
        if ($parent.length === 0) {
            $parent = $field.parent();
        }
        var $msg = $parent.find('.validacion-ve-msg');
        if ($msg.length === 0) {
            $msg = $('<div class="validacion-ve-msg text-danger small mt-1 font-weight-bold"></div>');
            $field.after($msg);
        }
        if (!resultado.valido) {
            $msg.html('<i class="fas fa-exclamation-circle mr-1"></i> ' + resultado.mensaje).show();
            $field.addClass('is-invalid').css('border-color', '#dc3545');
        } else {
            $msg.text('').hide();
            $field.removeClass('is-invalid').css('border-color', '');
        }
    }

    $(document).on('input', '.form-edicion-expediente-js .input-numeric, .vista-edicion-expediente .input-numeric', function () {
        let valor = this.value.replace(/[^0-9]/g, '');
        const maxLen = $(this).attr('maxlength');
        if (maxLen && valor.length > parseInt(maxLen, 10)) {
            valor = valor.substring(0, parseInt(maxLen, 10));
        }
        this.value = valor;
    });

    $(document).on('input', '.form-edicion-expediente-js .input-letters-only, .vista-edicion-expediente .input-letters-only', function () {
        let valor = this.value.replace(/[^a-zA-ZáéíóúÁÉÍÓÚñÑüÜ\s]/g, '');
        const maxLen = $(this).attr('maxlength');
        if (maxLen && valor.length > parseInt(maxLen, 10)) {
            valor = valor.substring(0, parseInt(maxLen, 10));
        }
        this.value = valor;
    });

    $(document).on('change', '.form-edicion-expediente-js .select-tipo-doc, .vista-edicion-expediente .select-tipo-doc', function () {
        const $card = $(this).closest('form, .modal-content, .card');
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

    $(document).on('input blur', '.form-edicion-expediente-js .input-doc-identidad, .vista-edicion-expediente .input-doc-identidad', function () {
        const $input = $(this);
        const valor = $input.val();
        if (!valor || !valor.trim()) {
            mostrarErrorValidacion($input, { valido: true, mensaje: '' });
            return;
        }
        const $card = $input.closest('form, .modal-content, .card');
        const $tipoSelect = $card.find('.select-tipo-doc');
        const tipo = $tipoSelect.val();
        var resultado = { valido: true, mensaje: '' };
        if (tipo === 'rif') {
            resultado = validarRIF(valor);
        } else if (tipo === 'pasaporte') {
            resultado = validarPasaporte(valor);
        } else if (tipo === 'cedula') {
            var valLimpio = valor.trim();
            if (!/^[0-9]{6,9}$/.test(valLimpio)) {
                resultado = { valido: false, mensaje: 'La cédula debe contener entre 6 y 9 dígitos numéricos.' };
            }
        }
        mostrarErrorValidacion($input, resultado);
    });

    $(document).on('change', '.form-edicion-expediente-js input[name*="fecha_inicio"], .form-edicion-expediente-js input[name*="fecha_fin"]', function () {
        const $card = $(this).closest('form, .modal-content, .card');
        const $ini = $card.find('input[name*="fecha_inicio"]');
        const $fin = $card.find('input[name*="fecha_fin"]');
        if ($ini.length && $fin.length && $ini.val() && $fin.val()) {
            var resFechas = validarRangoFechas($ini.val(), $fin.val());
            mostrarErrorValidacion($fin, resFechas);
        }
    });

    $(document).on('input blur', '.form-edicion-expediente-js input[name*="numero_inscripcion"]', function () {
        var valor = $(this).val();
        if (valor && valor.trim()) {
            mostrarErrorValidacion($(this), validarNumeroMilitar(valor));
        } else {
            mostrarErrorValidacion($(this), { valido: true, mensaje: '' });
        }
    });

    $(document).on('submit', '.form-edicion-expediente-js, form[id^="formEditarExp_"]', function (e) {
        const $form = $(this);
        let errorMsg = null;
        let $errorField = null;

        $form.find('input[type="date"]').each(function () {
            const val = $(this).val();
            const min = $(this).attr('min');
            const max = $(this).attr('max');
            const label = $(this).closest('.col-md-6, .mb-3, .form-group').find('label').first().text().replace('*', '').trim() || 'Fecha';

            if (val) {
                if (min && val < min) {
                    errorMsg = `El campo "${label}" no puede ser anterior a ${min}.`;
                    $errorField = $(this);
                    return false;
                }
                if (max && val > max) {
                    errorMsg = `El campo "${label}" no puede ser posterior a ${max}.`;
                    $errorField = $(this);
                    return false;
                }
            }
        });

        if (!errorMsg) {
            const $ini = $form.find('input[name*="fecha_inicio"]');
            const $fin = $form.find('input[name*="fecha_fin"]');
            if ($ini.length && $fin.length && $ini.val() && $fin.val()) {
                const resFechas = validarRangoFechas($ini.val(), $fin.val());
                if (!resFechas.valido) {
                    errorMsg = resFechas.mensaje;
                    $errorField = $fin;
                }
            }
        }

        if (!errorMsg) {
            const $numInput = $form.find('.input-doc-identidad');
            if ($numInput.length && $numInput.val()) {
                const $tipoSelect = $form.find('.select-tipo-doc');
                const tipo = $tipoSelect.val();
                const val = $numInput.val().trim();
                let resDoc = { valido: true, mensaje: '' };
                if (tipo === 'rif') resDoc = validarRIF(val);
                else if (tipo === 'pasaporte') resDoc = validarPasaporte(val);
                else if (tipo === 'cedula' && !/^[0-9]{6,9}$/.test(val)) {
                    resDoc = { valido: false, mensaje: 'La cédula debe contener entre 6 y 9 dígitos numéricos.' };
                }
                if (!resDoc.valido) {
                    errorMsg = resDoc.mensaje;
                    $errorField = $numInput;
                    mostrarErrorValidacion($numInput, resDoc);
                }
            }
        }

        if (!errorMsg) {
            const $visibleError = $form.find('.validacion-ve-msg:visible').first();
            if ($visibleError.length && $visibleError.text().trim()) {
                errorMsg = $visibleError.text().trim();
                $errorField = $visibleError.prev('input, select');
            }
        }

        if (errorMsg) {
            e.preventDefault();
            if ($errorField && $errorField.length) {
                $errorField.focus();
            }
            if (typeof Swal !== 'undefined') {
                Swal.fire({
                    icon: 'warning',
                    title: 'Dato Inválido',
                    text: errorMsg,
                    confirmButtonColor: '#2563eb'
                });
            } else if (window.showToast) {
                window.showToast('warning', 'Dato Inválido', errorMsg);
            } else {
                alert(errorMsg);
            }
            return false;
        }
    });

    const abrirId = window.EXPEDIENTE_ABRIR_ID || sessionStorage.getItem('asic_expediente_abrir');
    if (abrirId) {
        sessionStorage.removeItem('asic_expediente_abrir');
        const $modalToOpen = $('#modalDedicado_' + abrirId);
        if ($modalToOpen.length) {
            if ($modalToOpen.parent()[0] !== document.body) {
                $modalToOpen.appendTo('body');
            }
            $modalToOpen.modal('show');
            if (window.EXPEDIENTE_MODO_EDICION_ID && String(window.EXPEDIENTE_MODO_EDICION_ID) === String(abrirId)) {
                const $toggleBtn = $('#btnToggleEdit_' + abrirId);
                if ($toggleBtn.length) {
                    $toggleBtn.trigger('click');
                }
            }
        }
    }

});

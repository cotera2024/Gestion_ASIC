var planillaIdActual = null;
var estructuraActual = [];

function cerrarModal(id) {
    $(id).fadeOut(200);
    $('body').css('overflow', 'auto');
}

function abrirModal(id) {
    $(id).css('display', 'flex').hide().fadeIn(200);
    $('body').css('overflow', 'hidden');
}

$(document).ready(function() {

    if (typeof $ !== 'undefined' && $.fn.tooltip) {
        var selector = 'button, a.btn, a, .btn, .chip-btn, .btn-exit-modern, .btn-trigger-galeria, .reaccion-item, .encuesta-opcion, [role="button"], [title], [data-toggle="tooltip"]';
        $(document).on('mouseenter focus', selector, function() {
            var $el = $(this);
            if ($el.data('bs.tooltip')) return;
            var t = $el.attr('title') || $el.attr('data-original-title') || $el.attr('aria-label');
            if (t) t = String(t).trim();
            if (t === 'Botón de acción' || t === 'button' || t === 'action') t = null;
            if (!t) {
                var txt = $el.text().replace(/\s+/g, ' ').trim();
                if ($el.hasClass('btn-trigger-galeria')) t = 'Ver galería de fotos';
                else if ($el.hasClass('reaccion-item')) t = 'Reaccionar a esta publicación';
                else if ($el.hasClass('encuesta-opcion')) t = 'Votar por esta opción';
                else if ($el.find('.fa-comments').length) t = 'Ver comentarios';
                else if ($el.find('.fa-share-alt').length) t = 'Compartir noticia';
                else if ($el.find('.fa-download').length) t = 'Descargar archivo';
                else if ($el.find('.fa-heart').length || $el.hasClass('btn-reaction-trigger')) t = 'Reaccionar a la publicación';
                else if (txt && txt.length > 1 && txt.length <= 40) t = txt;
            }
            if (t) {
                $el.attr('data-original-title', t).removeAttr('title');
                $el.tooltip({
                    title: t,
                    trigger: 'hover',
                    boundary: 'viewport',
                    container: 'body',
                    placement: 'top',
                    fallbackPlacement: ['top', 'bottom', 'right', 'left'],
                    delay: { show: 100, hide: 30 }
                });
                if ($el.is(':hover')) {
                    setTimeout(function() {
                        if ($el.is(':hover') && $el.data('bs.tooltip')) {
                            $el.tooltip('show');
                        }
                    }, 20);
                }
            }
        });

        $(document).on('click mouseleave blur', selector, function() {
            var $el = $(this);
            if ($el.data('bs.tooltip')) $el.tooltip('hide');
        });

        $(window).on('scroll', function() {
            $('.tooltip.show').remove();
        });
    }

    $(document).on('click', '.btn-trigger-galeria', function() {
        const imagesData = $(this).data('images');
        const container = $('#carousel-inner-container');
        container.empty();

        if (!imagesData || imagesData.length === 0) return;

        imagesData.forEach((img, index) => {
            const activeClass = index === 0 ? 'active' : '';

            const slideHtml = `
                <div class="carousel-item ${activeClass}">
                    <div class="d-flex align-items-center justify-content-center h-100">
                        <img src="${img.url}" alt="Imagen">
                    </div>
                    <div class="carousel-caption-custom">
                        <a href="${img.url}" download class="btn btn-primary rounded-pill shadow-sm px-4">
                            <i class="fas fa-download mr-2"></i> Descargar
                        </a>
                    </div>
                </div>
            `;
            container.append(slideHtml);
        });
        $('#modalGalería').modal('show');
    });

    $(document).on('click', '.btn-fill-form', function() {
        const btn = $(this);
        const id = btn.data('id');
        planillaIdActual = id;

        try {
            let rawData = $('#form-data-' + id).text();
            estructuraActual = JSON.parse(rawData);
            if (typeof estructuraActual === 'string') {
                estructuraActual = JSON.parse(estructuraActual);
            }
            $('#modalPlanillaTitle').text(btn.data('title') || 'Formulario');
            $('#form-render-wrap').html('<div class="text-center py-4"><div class="spinner-border text-primary" role="status"></div></div>');
            abrirModal('#modalLlenarPlanilla');

            const cargar = (typeof window.cargarLibreria === 'function' && window.FORM_RENDER_URL)
                ? window.cargarLibreria(window.FORM_RENDER_URL)
                : Promise.resolve();

            cargar.then(function() {
                $('#form-render-wrap').empty().append('<form id="rendered-form"></form>');
                const formElement = $('form#rendered-form');
                formElement.formRender({
                    formData: estructuraActual,
                    dataType: 'json',
                    i18n: {
                        locale: 'es-ES',
                        location: window.FORMBUILDER_LANG_PATH || window.FORMBUILDER_URL || '/static/vendor/formbuilder/'
                    }
                });
                iniciarLogicaExcel(formElement, estructuraActual);
            }).catch(function(err) {
                console.error("Error al cargar form-render:", err);
                cerrarModal('#modalLlenarPlanilla');
                alert("No se pudo cargar el formulario.");
            });
        } catch(e) {
            console.error("Error al renderizar formulario:", e);
            alert("Error al cargar el formulario.");
        }
    });

    $('#btnEnviarDatos').click(function() {
        const btn = $(this);
        const form = document.getElementById('rendered-form');

        if($(form).find('.is-invalid:visible').length > 0) {
            alert("Por favor corrige los campos marcados en rojo antes de enviar.");
            return;
        }

        if(!form.checkValidity()) {
            form.reportValidity();
            return;
        }

        btn.prop('disabled', true).text('Enviando...');

        const raw = $(form).serializeArray();
        let datos = {};

        raw.forEach(x => {
            let n = x.name.replace('[]','');
            datos[n] = datos[n] ? [].concat(datos[n], x.value) : x.value;
        });

        const csrfToken = window.CSRF_TOKEN || $('input[name=csrfmiddlewaretoken]').val();

        $.ajax({
            url: '/noticias/' + planillaIdActual + '/',
            type: 'POST',
            data: {
                'action_llenar_planilla': '1',
                'csrfmiddlewaretoken': csrfToken,
                'datos': JSON.stringify(datos),
                ...datos
            },
            success: function(resp) {
                if (resp && resp.status === 'error') {
                    alert(resp.msg || "No se pudieron guardar los datos.");
                    return;
                }
                alert("Guardado exitosamente.");
                cerrarModal('#modalLlenarPlanilla');
            },
            error: function(xhr) {
                let msg = "Error al guardar los datos.";
                if (xhr && xhr.responseJSON && xhr.responseJSON.msg) {
                    msg = xhr.responseJSON.msg;
                }
                alert("" + msg);
            },
            complete: function() {
                btn.prop('disabled', false).text('Enviar Datos');
            }
        });
    });

});

function iniciarLogicaExcel($form, campos) {
    if (window.ASICMotorPlanillas && typeof window.ASICMotorPlanillas.iniciarLogicaExcel === 'function') {
        window.ASICMotorPlanillas.iniciarLogicaExcel($form, campos, {
            esEdicion: false,
            permitirAutocompletadoPersonal: Boolean(window.ASIC_AUTENTICADO),
        });
    }
}

window.verAdjuntos = function(id) {
    const content = $('#adjuntos-ocultos-' + id).html();
    if(!content || !content.trim()) {
        alert("Sin archivos adjuntos.");
        return;
    }
    $('#modalArchivosBody').html(content);
    abrirModal('#modalArchivos');
};

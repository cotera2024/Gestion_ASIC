function updateFileName(input) {
    const label = document.getElementById('label-file');
    const text = document.getElementById('text-file');

    if (input.files && input.files[0]) {
        text.textContent = input.files[0].name.substring(0, 30) + "...";
        label.classList.add('has-file');
        label.innerHTML = `<i class="fas fa-check-circle"></i> ${input.files[0].name}`;
    } else {
        text.textContent = "Adjuntar (Foto o PDF)";
        label.classList.remove('has-file');
    }
}

function toggleRespuesta(id) {
    $('#form-respuesta-' + id).slideToggle(200);

    setTimeout(() => {
        $('#form-respuesta-' + id).find('input[name="nombre"]').focus();
    }, 200);
}

function verArchivo(url, tipo) {
    const container = document.getElementById('visor-body');

    if (tipo === 'img') {
        container.innerHTML = `<img src="${url}" class="visor-img animate__animated animate__zoomIn">`;
    } else if (tipo === 'doc') {
        container.innerHTML = `<iframe src="${url}" class="visor-iframe animate__animated animate__fadeInUp"></iframe>`;
    }

    $('#modalVisor').modal('show');
}

$(document).ready(function() {
    if (typeof $ !== 'undefined' && $.fn.tooltip) {
        var selector = 'button, a.btn, a, .btn, .chip-btn, .btn-regresar, .btn-submit-comentario, .btn-responder, .btn-adjunto, .btn-close-visor, [role="button"], [title], [data-toggle="tooltip"]';
        $(document).on('mouseenter focus', selector, function() {
            var $el = $(this);
            if ($el.data('bs.tooltip')) return;
            var t = $el.attr('title') || $el.attr('data-original-title') || $el.attr('aria-label');
            if (t) t = String(t).trim();
            if (t === 'Botón de acción' || t === 'button' || t === 'action') t = null;
            if (!t) {
                var txt = $el.text().replace(/\s+/g, ' ').trim();
                if ($el.hasClass('btn-regresar')) t = 'Volver al portal de noticias';
                else if ($el.hasClass('btn-submit-comentario')) t = 'Publicar comentario';
                else if ($el.hasClass('btn-responder')) t = 'Responder a este comentario';
                else if ($el.hasClass('btn-adjunto')) t = 'Ver archivo adjunto';
                else if ($el.hasClass('btn-close-visor')) t = 'Cerrar visor';
                else if ($el.find('.fa-arrow-left').length) t = 'Regresar';
                else if ($el.find('.fa-paper-plane').length) t = 'Enviar respuesta';
                else if ($el.find('.fa-reply').length) t = 'Responder';
                else if ($el.find('.fa-paperclip').length) t = 'Adjuntar archivo';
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
});

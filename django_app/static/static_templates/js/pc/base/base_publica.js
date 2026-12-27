document.addEventListener('DOMContentLoaded', function () {

    document.body.addEventListener('click', function(e) {
        if(e.target.closest('a') || e.target.closest('button')) {
             if (window.playASIC) {
                 window.playASIC('toque');
             }
        }
    });

    if (typeof jQuery !== 'undefined' && jQuery.fn.tooltip) {
        var $ = jQuery;
        var selector = 'button, a.btn, a.nav-link, a.dropdown-item, input[type="submit"], input[type="button"], input[type="reset"], .btn, .chip-btn, .close, [role="button"], [title], .toggle-password, .btn-eye';

        $(document).on('mouseenter focus', selector, function() {
            var $el = $(this);
            if ($el.data('bs.tooltip')) return;

            var t = $el.attr('title') || $el.attr('data-original-title') || $el.attr('aria-label');
            if (t) t = String(t).trim();
            if (t === 'Botón de acción' || t === 'button' || t === 'action') t = null;
            if (!t) {
                var txt = $el.text().replace(/\s+/g, ' ').trim();
                var val = ($el.val() || '').trim();
                if (val && $el.is('input[type="submit"], input[type="button"]')) t = val;
                else if ($el.hasClass('toggle-password') || $el.find('.fa-eye, .fa-eye-slash').length) t = 'Mostrar u ocultar contraseña';
                else if (txt && txt.length > 1 && txt.length <= 40) t = txt;
                else if ($el.find('.fa-sign-in-alt, .fa-lock').length) t = 'Iniciar sesión en el sistema';
                else if ($el.find('.fa-user-plus').length) t = 'Registrar nueva cuenta';
                else if ($el.find('.fa-key').length) t = 'Recuperar contraseña';
                else if ($el.find('.fa-arrow-left').length) t = 'Regresar al inicio';
                else if ($el.find('.fa-paper-plane').length) t = 'Enviar mensaje o solicitud';
                else if ($el.find('.fa-home').length) t = 'Página Principal';
                else if ($el.find('.fa-info-circle').length) t = 'Acerca del CDI';
                else if ($el.find('.fa-envelope').length) t = 'Contacto y Soporte';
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

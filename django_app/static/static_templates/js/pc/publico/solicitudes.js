document.addEventListener("DOMContentLoaded", () => {

    iniciarParticulas(document.getElementById('tsparticles'), 100);

    if (typeof $ !== 'undefined') {
        if ($.fn.tooltip) {
            $(document).on('mouseenter focus', 'a, button, .export-link', function() {
                var $el = $(this);
                if ($el.data('bs.tooltip')) return;
                var t = $el.attr('title') || $el.attr('data-original-title') || $el.text().replace(/\s+/g, ' ').trim();
                if (t) t = String(t).trim();
                if (t === 'Botón de acción' || t === 'button' || t === 'action') t = null;
                if (t && t.length >= 2 && t.length <= 50) {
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
            $(document).on('click mouseleave blur', 'a, button, .export-link', function() {
                var $el = $(this);
                if ($el.data('bs.tooltip')) $el.tooltip('hide');
            });
            $(window).on('scroll', function() {
                $('.tooltip.show').remove();
            });
        }

        $('a.nav-link, .sidebar a, .btn, .export-link').on('click', function(e){
            const url = $(this).attr('href');

            if(!url || url === '#' || $(this).attr('target') === '_blank') return true;

            e.preventDefault();

            $('body').fadeOut(200, function() {
                window.location.href = url;
            });
        });
    }
});

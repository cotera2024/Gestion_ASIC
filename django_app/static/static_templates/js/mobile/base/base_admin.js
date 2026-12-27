window.jqMaestro = window.jQuery;

function deducirTooltipContextualMobile(el) {
    var $el = $(el);
    var t = $el.attr('title') || $el.attr('data-original-title') || $el.attr('aria-label') || $el.data('label');
    if (t && String(t).trim()) {
        var strT = String(t).trim();
        var lowerT = strT.toLowerCase();
        if (strT !== 'Botón de acción' && lowerT !== 'button' && lowerT !== 'action' && lowerT !== 'accion') {
            return strT;
        }
    }

    var val = ($el.val() || '').trim();
    if ($el.is('input[type="submit"]') && val) return val;
    if ($el.is('input[type="button"]') && val) return val;
    if ($el.is('input[type="search"]') || $el.hasClass('search')) return 'Buscar registros';
    if ($el.is('input[type="file"]')) return 'Seleccionar archivo';
    if ($el.is('input[type="checkbox"]')) return 'Activar o desactivar';

    if ($el.hasClass('btn-ver-detalles') || $el.hasClass('view-btn')) return 'Ver expediente completo';
    if ($el.hasClass('edit-btn')) return 'Modificar registro';
    if ($el.hasClass('egresar-btn')) return 'Egresar trabajador';
    if ($el.hasClass('suspender-btn')) return 'Suspender trabajador';
    if ($el.hasClass('reposar-btn')) return 'Reposo médico';
    if ($el.hasClass('incapacitar-btn')) return 'Incapacidad médica';
    if ($el.hasClass('jubilar-btn')) return 'Procesar jubilación';
    if ($el.hasClass('fallecer-btn')) return 'Registrar fallecimiento';
    if ($el.hasClass('remove-form') || $el.hasClass('btn-remove')) return 'Eliminar';
    if ($el.hasClass('btn-trigger-upload')) return 'Subir archivo';
    if ($el.hasClass('btn-save-all')) return 'Guardar todos los registros';

    if ($el.find('.fa-trash, .fa-trash-alt').length) return 'Eliminar';
    if ($el.find('.fa-pen, .fa-edit').length) return 'Editar';
    if ($el.find('.fa-eye').length) return 'Ver detalles';
    if ($el.find('.fa-plus').length) return 'Nuevo';
    if ($el.find('.fa-download').length) return 'Descargar';
    if ($el.find('.fa-save, .fa-check').length) return 'Guardar';
    if ($el.find('.fa-user-check').length) return 'Jubilar';
    if ($el.find('.fa-archive').length) return 'Egresar';
    if ($el.find('.fa-ban').length) return 'Suspender';
    if ($el.find('.fa-bed').length) return 'Reposo';
    if ($el.find('.fa-wheelchair').length) return 'Incapacidad';
    if ($el.find('.fa-skull-crossbones').length) return 'Fallecimiento';
    if ($el.find('.fa-arrow-left').length) return 'Regresar';
    if ($el.find('.fa-robot').length) return 'Asistente IA';
    if ($el.find('.fa-envelope').length) return 'Gmail';
    if ($el.find('.fa-newspaper').length) return 'Noticias';
    if ($el.find('.fa-cog').length) return 'Ajustes';
    if ($el.find('.fa-tachometer-alt').length) return 'Reportes';
    if ($el.find('.fa-users').length) return 'Trabajadores';
    if ($el.find('.fa-file-signature').length) return 'Planillas';
    if ($el.find('.fa-file-alt').length) return 'Constancias';
    if ($el.find('.fa-bell').length) return 'Notificaciones';
    if ($el.find('.fa-home').length) return 'Inicio';
    if ($el.find('.fa-power-off').length) return 'Cerrar sesión';
    if ($el.find('.fa-search').length) return 'Buscar';
    if ($el.find('.fa-times, .fa-close').length || $el.hasClass('close')) return 'Cerrar';

    var txt = $el.text().replace(/\s+/g, ' ').trim();
    if (txt && txt.length > 1 && txt.length <= 35) return txt;

    return null;
}

function inicializarTooltipsGlobalesMobile() {
    if (typeof $ === 'undefined' || !$.fn.tooltip) return;

    if (window.jQuery && window.jQuery.widget && window.jQuery.ui && window.jQuery.ui.tooltip) {
        window.jQuery.widget.bridge('uitooltip', window.jQuery.ui.tooltip);
    }

    var selector = 'button, a.btn, a.nav-link, a.chip-btn, .action-confirm-btn, .chip-btn, .close, [data-toggle="tooltip"], [title]';

    $(document).on('touchstart mouseenter', selector, function() {
        var el = this;
        var $el = $(el);
        if ($el.data('bs.tooltip')) return;
        if (window.matchMedia && window.matchMedia('(hover: none)').matches) return;

        var tipTexto = deducirTooltipContextualMobile(el);
        if (!tipTexto) return;

        $el.attr('data-original-title', tipTexto).removeAttr('title');
        $el.tooltip({
            title: tipTexto,
            trigger: 'hover',
            boundary: 'viewport',
            container: 'body',
            placement: 'top',
            fallbackPlacement: ['top', 'bottom', 'right', 'left'],
            delay: { show: 150, hide: 40 }
        });

        if ($el.is(':hover')) {
            setTimeout(function() {
                if ($el.is(':hover') && $el.data('bs.tooltip')) {
                    $el.tooltip('show');
                }
            }, 20);
        }
    });

    $(document).on('click touchend', selector, function() {
        var $el = $(this);
        if ($el.data('bs.tooltip')) {
            setTimeout(function() { $el.tooltip('hide'); }, 1200);
        }
    });

    $(window).on('scroll', function() {
        $('.tooltip.show').remove();
    });
}

function initPluginsMobile() {
    inicializarTooltipsGlobalesMobile();
    const backdrop = document.querySelector('.modal-backdrop');
    if (backdrop) backdrop.remove();
    document.body.classList.remove('modal-open');
    document.body.style.paddingRight = '0';
}

function gestionarNotificacionesMobile(forzarRecordatorio = false) {
    const badge = document.querySelector('.badge-counter-mobile') || document.querySelector('.badge-counter');
    const bellLink = document.querySelector('.mobile-navbar a[aria-label="Notificaciones"]');
    const bellIcon = bellLink ? bellLink.querySelector('.fa-bell') : null;
    if (!badge) {
        if (bellLink) bellLink.classList.remove('notif-bell-pulse');
        if (bellIcon) bellIcon.classList.remove('campana-vibrante');
        return;
    }

    let textoNumero = badge.textContent || badge.innerText || '0';
    const cantidad = parseInt(textoNumero.trim(), 10) || 0;

    if (cantidad > 0) {
        badge.style.display = 'inline-block';
        if (bellLink) bellLink.classList.add('notif-bell-pulse');
        if (bellIcon) bellIcon.classList.add('campana-vibrante');
        const ultimaCant = parseInt(sessionStorage.getItem('last_notif_count_mobile') || '0', 10);
        if (cantidad > ultimaCant || forzarRecordatorio) {
            if (window.ASIC_Audio) {
                window.ASIC_Audio.play('notification').catch(function() {});
            }
            if (window.ASIC_vibrar) window.ASIC_vibrar('warning');
        }
    } else {
        badge.style.display = 'none';
        if (bellLink) bellLink.classList.remove('notif-bell-pulse');
        if (bellIcon) bellIcon.classList.remove('campana-vibrante');
    }
    sessionStorage.setItem('last_notif_count_mobile', String(cantidad));
}

window.actualizarBadgesGlobales = function(accion, valorExacto) {
    const badges = document.querySelectorAll('.badge-counter-mobile, .badge-counter');
    let valorFinal = (typeof valorExacto === 'number') ? Math.max(0, valorExacto) : 0;
    badges.forEach(badge => {
        let val = parseInt(badge.textContent || '0', 10) || 0;
        if (typeof valorExacto === 'number') val = Math.max(0, valorExacto);
        else if (accion === 'limpiar' || accion === 'cero') val = 0;
        else if (accion === 'sumar') val += 1;
        else if (accion === 'restar' && val > 0) val -= 1;
        badge.textContent = val;
        badge.style.display = val > 0 ? 'inline-block' : 'none';
        valorFinal = val;
    });
    const bellLink = document.querySelector('.mobile-navbar a[aria-label="Notificaciones"]');
    const bellIcon = bellLink ? bellLink.querySelector('.fa-bell') : null;
    if (bellLink) bellLink.classList.toggle('notif-bell-pulse', valorFinal > 0);
    if (bellIcon) bellIcon.classList.toggle('campana-vibrante', valorFinal > 0);
    sessionStorage.setItem('last_notif_count_mobile', String(valorFinal));
};

function inicializarLoaderMobile() {
    const loader = document.getElementById('page-loader');
    if (loader) {
        loader.style.display = 'none';
    }
}

function sincronizarPestanaActiva() {
    const path = window.location.pathname;
    document.querySelectorAll('.bottom-nav .nav-item-mobile').forEach(item => {
        const href = item.getAttribute('href');
        if (href && href !== '#' && path.startsWith(href) && href !== '/') {
            item.classList.add('active');
        }
    });
}

function inicializarBotonesExportarMobile() {
    if (typeof $ === 'undefined') return;
    $(document).off('click', '.btn-validar-export').on('click', '.btn-validar-export', function(e) {
        e.preventDefault();
        var btn = $(this);
        var url = btn.data('url') || btn.attr('href');

        if (typeof $('#menuAccionesModal').modal === 'function') {
            $('#menuAccionesModal').modal('hide');
        }

        if (window.ADMIN_URLS && window.ADMIN_URLS.verificar_plantel) {
            $.ajax({
                url: window.ADMIN_URLS.verificar_plantel,
                type: 'GET',
                dataType: 'json',
                success: function(data) {
                    if (data.completo) {
                        window.location.href = url;
                    } else {
                        if (window.showToast) {
                            window.showToast('warning', 'Faltan Datos', 'Por favor complete la configuración del plantel en el apartado configuración antes de exportar.', 3500);
                        } else if (typeof Swal !== 'undefined') {
                            Swal.fire({
                                toast: true,
                                position: 'top-end',
                                title: 'Faltan Datos',
                                text: 'Por favor complete la configuración del plantel en el apartado configuracion antes de exportar.',
                                icon: 'warning',
                                showConfirmButton: false,
                                timer: 3500,
                                timerProgressBar: true
                            });
                        } else {
                            alert('Faltan Datos: Por favor complete la configuración del plantel en el apartado configuracion antes de exportar.');
                        }
                    }
                },
                error: function() {
                    window.location.href = url;
                }
            });
        } else {
            window.location.href = url;
        }
    });
}

function inicializarMascaraTelefonoMobile() {
    document.addEventListener('input', function(e) {
        const input = e.target;
        if (!input || !input.matches) return;
        if (input.matches('input[name="telefono"], #id_telefono, input[type="tel"], input[name$="-telefono"]')) {
            let val = input.value.replace(/\D/g, '');
            if (val.length > 11) {
                val = val.substring(0, 11);
            }
            if (val.length > 4) {
                input.value = val.substring(0, 4) + '-' + val.substring(4);
            } else {
                input.value = val;
            }
        }
    });
}

function inicializarProteccionFormulariosMobile() {
    window._formModificado = false;

    document.addEventListener('input', function(e) {
        const form = e.target.closest('form');
        if (form && form.method && form.method.toUpperCase() === 'POST') {
            if (!form.matches('.no-dirty-check, form[role="search"], form[action*="logout"], .dataTable-filter-form')) {
                window._formModificado = true;
            }
        }
    });

    document.addEventListener('change', function(e) {
        const form = e.target.closest('form');
        if (form && form.method && form.method.toUpperCase() === 'POST') {
            if (!form.matches('.no-dirty-check, form[role="search"], form[action*="logout"], .dataTable-filter-form')) {
                window._formModificado = true;
            }
        }
    });

    document.addEventListener('submit', function() {
        window._formModificado = false;
    });

    window.addEventListener('beforeunload', function(e) {
        if (window._formModificado) {
            e.preventDefault();
            e.returnValue = 'Tienes cambios no guardados en el formulario. ¿Seguro que deseas salir?';
            return e.returnValue;
        }
    });
}

function inicializarFabSheetMobile() {
    if (typeof window.jQuery === 'undefined') return;
    var $ = window.jQuery;

    $(document).on('show.bs.modal', '#menuAccionesModal', function() {
        document.body.classList.add('fab-sheet-open');
    });

    $(document).on('hidden.bs.modal', '#menuAccionesModal', function() {
        document.body.classList.remove('fab-sheet-open');
    });

    $(document).on('click', '#btnFabCenterToggle', function(e) {
        if ($('#menuAccionesModal').hasClass('show')) {
            e.preventDefault();
            e.stopPropagation();
            $('#menuAccionesModal').modal('hide');
        }
    });
}

document.addEventListener('DOMContentLoaded', function() {
    initPluginsMobile();
    inicializarLoaderMobile();
    inicializarFabSheetMobile();
    gestionarNotificacionesMobile(true);
    setInterval(function() { if (!document.hidden) gestionarNotificacionesMobile(true); }, 300000);
    sincronizarPestanaActiva();
    inicializarBotonesExportarMobile();
    inicializarMascaraTelefonoMobile();
    inicializarProteccionFormulariosMobile();
    inicializarPrefetchTactilMobile();

    if (window.jQuery) {
        window.jQuery(document).on('scroll', '.dataTables_scrollBody', function() {
            var scrollPos = this.scrollLeft;
            var wrapper = this.closest('.dataTables_scroll');
            if (wrapper) {
                var headerDiv = wrapper.querySelector('.dataTables_scrollHead');
                if (headerDiv) headerDiv.scrollLeft = scrollPos;
            }
        });
    }
});

function inicializarPrefetchTactilMobile() {
    var prefetched = new Set();
    var ignorar = /logout|salir|eliminar|borrar|descargar|exportar|pdf|excel|imprimir/i;

    document.addEventListener('touchstart', function(ev) {
        var enlace = ev.target && ev.target.closest ? ev.target.closest('a[href]') : null;
        if (!enlace) return;
        var href = enlace.getAttribute('href');
        if (!href || href.startsWith('#') || href.startsWith('javascript:') || enlace.target === '_blank' || enlace.hasAttribute('download')) {
            return;
        }
        try {
            var url = new URL(href, window.location.origin);
            if (url.origin !== window.location.origin) return;
            if (url.href === window.location.href || prefetched.has(url.href)) return;
            if (ignorar.test(url.pathname)) return;
            prefetched.add(url.href);
            var link = document.createElement('link');
            link.rel = 'prefetch';
            link.as = 'document';
            link.href = url.href;
            document.head.appendChild(link);
        } catch (e) {}
    }, { passive: true });
}

window.addEventListener('pageshow', function() {
    inicializarLoaderMobile();
    initPluginsMobile();
});

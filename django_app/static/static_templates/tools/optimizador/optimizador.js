window.jqMaestro = window.jQuery;

function cerrarMenuSeguro() {
    if (typeof $ !== 'undefined' && $.fn.collapse) {
        $('.navbar-collapse').collapse('hide');
    } else {
        var nav = document.querySelector('.navbar-collapse');
        if (nav) nav.classList.remove('show');
    }
}

function deducirTooltipContextualDesktop(el) {
    if (!el) return null;
    var $el = $(el);

    var t = $el.attr('title') || $el.attr('data-original-title') || $el.attr('aria-label') || $el.data('label') || $el.data('title');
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
    if ($el.is('input[type="reset"]')) return 'Restablecer valores del formulario';
    if ($el.is('input[type="search"]') || $el.hasClass('search') || $el.attr('type') === 'search') return 'Buscar registros...';
    if ($el.is('input[type="file"]')) return 'Seleccionar archivo local para cargar';
    if ($el.is('input[type="checkbox"]')) {
        var chkLabel = $el.closest('label').text().trim() || $el.next('label').text().trim();
        return chkLabel ? ('Activar o desactivar: ' + chkLabel) : 'Activar o desactivar opción';
    }
    if ($el.is('input[type="radio"]')) {
        var radLabel = $el.closest('label').text().trim() || $el.next('label').text().trim();
        return radLabel ? ('Seleccionar: ' + radLabel) : 'Seleccionar esta opción';
    }
    if ($el.is('select')) return 'Seleccionar opción de la lista desplegable';

    if ($el.hasClass('btn-ver-detalles') || $el.hasClass('view-btn') || $el.hasClass('btn-ver')) return 'Ver expediente y detalles completos';
    if ($el.hasClass('edit-btn') || $el.hasClass('btn-edit') || $el.hasClass('btn-editar')) return 'Modificar información de este registro';
    if ($el.hasClass('egresar-btn') || $el.hasClass('btn-egresar')) return 'Procesar egreso del trabajador';
    if ($el.hasClass('suspender-btn') || $el.hasClass('btn-suspender')) return 'Suspender temporalmente al trabajador';
    if ($el.hasClass('reposar-btn') || $el.hasClass('btn-reposar')) return 'Registrar reposo médico';
    if ($el.hasClass('incapacitar-btn') || $el.hasClass('btn-incapacitar')) return 'Registrar incapacidad médica';
    if ($el.hasClass('jubilar-btn') || $el.hasClass('btn-jubilar')) return 'Procesar jubilación del trabajador';
    if ($el.hasClass('fallecer-btn') || $el.hasClass('btn-fallecer')) return 'Registrar fallecimiento del trabajador';
    if ($el.hasClass('remove-form') || $el.hasClass('btn-remove') || $el.hasClass('btn-eliminar') || $el.hasClass('delete-btn')) return 'Eliminar elemento';
    if ($el.hasClass('btn-trigger-upload') || $el.hasClass('btn-subir')) return 'Cargar archivo al servidor';
    if ($el.hasClass('btn-save-all') || $el.hasClass('btn-guardar-todo')) return 'Guardar todos los registros';
    if ($el.hasClass('btn-export') || $el.hasClass('btn-validar-export') || $el.hasClass('buttons-excel') || $el.hasClass('btn-excel')) return 'Exportar datos a Microsoft Excel';
    if ($el.hasClass('buttons-pdf') || $el.hasClass('btn-pdf')) return 'Exportar a formato PDF';
    if ($el.hasClass('buttons-print') || $el.hasClass('btn-print') || $el.hasClass('btn-imprimir')) return 'Imprimir listado oficial';
    if ($el.hasClass('buttons-copy') || $el.hasClass('btn-copiar')) return 'Copiar datos al portapapeles';
    if ($el.hasClass('btn-fullscreen') || $el.hasClass('fullscreen-btn')) return 'Abrir en pantalla completa';
    if ($el.hasClass('btn-refresh') || $el.hasClass('btn-recargar')) return 'Recargar y actualizar vista';
    if ($el.hasClass('btn-filtro') || $el.hasClass('filter-btn')) return 'Filtrar registros';
    if ($el.hasClass('page-link') || $el.hasClass('paginate_button')) return 'Navegar a la página';
    if ($el.hasClass('nav-link') || $el.hasClass('dropdown-item')) {
        var navTxt = $el.text().replace(/\s+/g, ' ').trim();
        if (navTxt && navTxt.length <= 40) return navTxt;
    }
    if ($el.hasClass('toast-close-btn') || $el.hasClass('close') || $el.attr('data-dismiss') === 'modal') return 'Cerrar ventana';
    if ($el.hasClass('swal2-confirm')) return 'Confirmar operación';
    if ($el.hasClass('swal2-cancel')) return 'Cancelar operación';

    if ($el.find('.fa-trash, .fa-trash-alt').length) return 'Eliminar';
    if ($el.find('.fa-pen, .fa-edit, .fa-pencil-alt').length) return 'Editar registro';
    if ($el.find('.fa-eye').length) return 'Ver detalles';
    if ($el.find('.fa-plus, .fa-plus-circle').length) return 'Agregar nuevo';
    if ($el.find('.fa-download').length) return 'Descargar';
    if ($el.find('.fa-upload').length) return 'Cargar archivo';
    if ($el.find('.fa-save, .fa-check, .fa-check-circle').length) return 'Guardar cambios';
    if ($el.find('.fa-user-check').length) return 'Procesar jubilación';
    if ($el.find('.fa-archive').length) return 'Procesar egreso';
    if ($el.find('.fa-ban').length) return 'Suspender';
    if ($el.find('.fa-bed').length) return 'Reposo médico';
    if ($el.find('.fa-wheelchair').length) return 'Incapacidad médica';
    if ($el.find('.fa-skull-crossbones').length) return 'Registrar fallecimiento';
    if ($el.find('.fa-arrow-left, .fa-chevron-left').length) return 'Regresar a la página anterior';
    if ($el.find('.fa-arrow-right, .fa-chevron-right').length) return 'Avanzar';
    if ($el.find('.fa-robot').length) return 'Asistente Inteligente ASIC';
    if ($el.find('.fa-envelope, .fa-envelope-open-text').length) return 'Gestión de Correos Institucionales';
    if ($el.find('.fa-newspaper').length) return 'Portal de Noticias y Encuestas';
    if ($el.find('.fa-cog, .fa-cogs, .fa-sliders-h').length) return 'Ajustes y Configuración del Sistema';
    if ($el.find('.fa-tachometer-alt, .fa-chart-bar, .fa-chart-pie, .fa-chart-line').length) return 'Panel de Métricas y Estadísticas';
    if ($el.find('.fa-users, .fa-user-friends').length) return 'Directorio de Personal y Trabajadores';
    if ($el.find('.fa-file-signature, .fa-file-contract').length) return 'Planillas y Formularios Digitales';
    if ($el.find('.fa-file-alt, .fa-file-invoice').length) return 'Constancias Laborales Oficiales';
    if ($el.find('.fa-bell').length) return 'Bandeja de Notificaciones';
    if ($el.find('.fa-home').length) return 'Panel Principal (Inicio)';
    if ($el.find('.fa-power-off, .fa-sign-out-alt').length) return 'Cerrar sesión de usuario';
    if ($el.find('.fa-search').length) return 'Buscar en el sistema';
    if ($el.find('.fa-print').length) return 'Imprimir documento';
    if ($el.find('.fa-file-excel').length) return 'Descargar hoja de cálculo Excel';
    if ($el.find('.fa-file-pdf').length) return 'Descargar documento PDF';
    if ($el.find('.fa-copy').length) return 'Copiar datos';
    if ($el.find('.fa-sync, .fa-sync-alt, .fa-redo').length) return 'Actualizar registros';
    if ($el.find('.fa-folder, .fa-folder-open').length) return 'Expedientes Digitales';
    if ($el.find('.fa-shield-alt, .fa-lock').length) return 'Seguridad del Sistema';
    if ($el.find('.fa-cloud-upload-alt, .fa-cloud-download-alt, .fa-hdd').length) return 'Búnker de Respaldos Híbrido';
    if ($el.find('.fa-id-card').length) return 'Documento de Identidad';
    if ($el.find('.fa-question-circle, .fa-info-circle').length) return 'Información y Ayuda';
    if ($el.find('.fa-times, .fa-close').length || $el.hasClass('close')) return 'Cerrar';

    var ph = $el.attr('placeholder');
    if (ph && String(ph).trim().length > 2) return String(ph).trim();

    var txt = $el.text().replace(/\s+/g, ' ').trim();
    if (txt && txt.length >= 2 && txt.length <= 40) return txt;

    return null;
}

function inicializarTooltipsGlobalesDesktop() {
    if (typeof $ === 'undefined' || !$.fn.tooltip) return;

    if (window.jQuery && window.jQuery.widget && window.jQuery.ui && window.jQuery.ui.tooltip) {
        window.jQuery.widget.bridge('uitooltip', window.jQuery.ui.tooltip);
    }

    var selector = 'button, a.btn, a.nav-link, a.dropdown-item, a.chip-btn, .btn, .chip-btn, .action-confirm-btn, .close, .toast-close-btn, [role="button"], [data-toggle="tooltip"], [data-toggle="modal"], [data-toggle="tab"], [data-toggle="collapse"], .paginate_button, input[type="submit"], input[type="button"], input[type="reset"], [title]';

    $(document).on('mouseenter focus', selector, function(e) {
        var el = this;
        var $el = $(el);
        if ($el.data('bs.tooltip')) return;

        var tipTexto = deducirTooltipContextualDesktop(el);
        if (!tipTexto) return;

        $el.attr('data-original-title', tipTexto).removeAttr('title');
        $el.tooltip({
            title: tipTexto,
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
    });

    $(document).on('click mouseleave blur', selector, function() {
        var $el = $(this);
        if ($el.data('bs.tooltip')) {
            $el.tooltip('hide');
        }
    });

    $(window).on('scroll', function() {
        $('.tooltip.show').remove();
    });

    $(document).on('show.bs.modal hide.bs.modal', function() {
        $('.tooltip').remove();
    });
}

function initPlugins() {
    inicializarTooltipsGlobalesDesktop();

    const backdrop = document.querySelector('.modal-backdrop');
    if (backdrop) backdrop.remove();

    document.body.classList.remove('modal-open');
    document.body.style.paddingRight = '0';

    document.documentElement.style.overflow = 'auto';
    document.documentElement.style.height = 'auto';
    document.body.style.overflow = 'auto';
    document.body.style.height = 'auto';
}

function gestionarNotificaciones(forzarRecordatorio = false) {
    const tarjeta = document.getElementById('notificacion-flotante');
    const badges = document.querySelectorAll('.badge-counter');
    const userDropdown = document.getElementById('userDropdown');

    if (!badges.length) return;
    let textoNumero = badges[0].textContent || badges[0].innerText || '0';
    const cantidad = parseInt(textoNumero.trim());

    if (cantidad > 0) {
        if (userDropdown) userDropdown.classList.add('glow-admin');
        badges.forEach(b => { b.style.display = 'inline-block'; });
    } else {
        if (userDropdown) userDropdown.classList.remove('glow-admin');
        badges.forEach(b => { b.style.display = 'none'; });
        if (tarjeta) tarjeta.style.display = 'none';
        return;
    }

    const ultimaCant = parseInt(sessionStorage.getItem('last_notif_count') || '0');

    if (cantidad > 0 && (cantidad > ultimaCant || forzarRecordatorio) && tarjeta) {
        tarjeta.style.display = 'flex';
        if (window.ASIC_Audio) {
            window.ASIC_Audio.play('notification').catch(function() {});
        }
        setTimeout(() => {
            tarjeta.style.display = 'none';
        }, 3000);
    }
    sessionStorage.setItem('last_notif_count', cantidad);
}

function inicializarTransiciones() {

    $(document).on('click', 'a', function(e) {
        var link = $(this);
        var href = link.attr('href');
        var target = link.attr('target');

        if (!href || href === '#' || href.startsWith('javascript') || target === '_blank' || link.hasClass('btn-validar-export')) {
            return;
        }

        if (href.startsWith('/') || href.indexOf(window.location.origin) !== -1) {
            if (e.ctrlKey || e.shiftKey || e.metaKey || e.which === 2) return;

            cerrarMenuSeguro();
        }
    });
}

document.addEventListener('DOMContentLoaded', function() {
    initPlugins();
    gestionarNotificaciones(true);
    setInterval(() => { if (!document.hidden) gestionarNotificaciones(true); }, 300000);

    inicializarTransiciones();

    $(document).on('click', '.btn-validar-export', function(e) {
        e.preventDefault();
        var btn = $(this);
        var url = btn.data('url') || btn.attr('href');

        cerrarMenuSeguro();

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
                            window.showToast('warning', 'Faltan Datos', 'Por favor complete la configuración del plantel en el apartado Supremo antes de exportar.', 3500);
                        } else if (typeof Swal !== 'undefined') {
                            Swal.fire({
                                toast: true,
                                position: 'top-end',
                                title: 'Faltan Datos',
                                text: 'Por favor complete la configuración del plantel en el apartado Supremo antes de exportar.',
                                icon: 'warning',
                                showConfirmButton: false,
                                timer: 3500,
                                timerProgressBar: true
                            });
                        } else {
                            alert('Faltan Datos: Por favor complete la configuración del plantel en el apartado Supremo antes de exportar.');
                        }
                    }
                },
                error: function() {
                    console.error("No se pudo validar el plantel. Navegando por defecto...");
                    window.location.href = url;
                }
            });
        } else {
            window.location.href = url;
        }
    });
});

window.actualizarBadgesGlobales = function(accion) {
    const badges = document.querySelectorAll('.badge-counter');
    badges.forEach(badge => {
        let val = parseInt(badge.textContent || '0');
        if (accion === 'limpiar') val = 0;
        else if (accion === 'restar' && val > 0) val--;
        badge.textContent = val;
    });
    gestionarNotificaciones(false);
};

(function desactivarAnimacionesGraficos() {
    window.Apex = {
        chart: {
            animations: {
                enabled: false,
                animateGradually: { enabled: false },
                dynamicAnimation: { enabled: false }
            }
        }
    };

    function aplicarChartJs() {
        if (window.Chart && window.Chart.defaults && window.Chart.defaults.global) {
            window.Chart.defaults.global.animation = false;
            window.Chart.defaults.global.hover.animationDuration = 0;
            window.Chart.defaults.global.responsiveAnimationDuration = 0;
        }
    }

    aplicarChartJs();
    document.addEventListener('DOMContentLoaded', aplicarChartJs);
})();

(function modoTostadora() {
    if (window.jQuery) {
        window.jQuery.fx.off = true;
    }
    document.addEventListener('DOMContentLoaded', function() {
        if (window.jQuery) {
            window.jQuery.fx.off = true;
        }
        document.querySelectorAll('.modal.fade, .tab-pane.fade, .alert.fade').forEach(function(el) {
            el.classList.remove('fade');
        });
    });
})();

window.jqMaestro = window.jQuery;

function cerrarMenuSeguro() {
    if (typeof $ !== 'undefined' && $.fn.collapse) {
        $('.navbar-collapse').collapse('hide');
    } else {
        var nav = document.querySelector('.navbar-collapse');
        if (nav) nav.classList.remove('show');
    }
}

function initPlugins() {
    if (typeof $ !== 'undefined' && $.fn.tooltip) {
        $('[data-toggle="tooltip"]').tooltip('dispose').tooltip();
    }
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
        document.querySelectorAll('.fa-bell').forEach(ic => ic.classList.add('campana-vibrante', 'text-danger'));
    } else {
        if (userDropdown) userDropdown.classList.remove('glow-admin');
        badges.forEach(b => { b.style.display = 'none'; });
        document.querySelectorAll('.fa-bell').forEach(ic => ic.classList.remove('campana-vibrante', 'text-danger'));
        document.querySelectorAll('.notif-bell-pulse').forEach(el => el.classList.remove('notif-bell-pulse'));
        if (tarjeta) tarjeta.style.display = 'none';
        sessionStorage.setItem('last_notif_count', '0');
        return;
    }

    const ultimaCant = parseInt(sessionStorage.getItem('last_notif_count') || '0');

    if (cantidad > 0 && (cantidad > ultimaCant || forzarRecordatorio) && tarjeta) {
        tarjeta.style.display = 'none';
        tarjeta.offsetHeight;
        tarjeta.style.display = 'flex';

        if (window.ASIC_Audio) {
            window.ASIC_Audio.play('notification').catch(function(e) {});
        }

        requestAnimationFrame(() => {
            tarjeta.style.opacity = '1';
            tarjeta.style.transform = 'translateY(0)';
        });

        setTimeout(() => {
            tarjeta.style.opacity = '0';
            tarjeta.style.transform = 'translateY(50px)';
            setTimeout(() => { tarjeta.style.display = 'none'; }, 500);
        }, 3000);
    }
    sessionStorage.setItem('last_notif_count', cantidad);
}

function inicializarTransicionOverlay() {
    var overlay = document.getElementById('page-transition-overlay');
    if (!overlay) return;

    function hideOverlay() {
        overlay.classList.remove('active');
        sessionStorage.removeItem('transitionActive');
    }

    function showOverlay() {
        overlay.classList.add('active');
        sessionStorage.setItem('transitionActive', '1');
    }

    if (sessionStorage.getItem('transitionActive') === '1') {
        showOverlay();
        let overlayRemoved = false;

        window.addEventListener('load', function() {
            if (!overlayRemoved) {
                overlayRemoved = true;
                setTimeout(hideOverlay, 150);
            }
        });

        setTimeout(function() {
            if (!overlayRemoved) {
                overlayRemoved = true;
                hideOverlay();
            }
        }, 2000);
    }

    $(document).on('click', 'a:not([target="_blank"]):not([data-no-transition]):not([data-post])', function(e) {

        if (e.isDefaultPrevented()) {
            return;
        }
        var href = $(this).attr('href');
        if (!href || href === '#' || href === 'javascript:void(0);' || href.startsWith('mailto:') || href.startsWith('tel:')) {
            return;
        }
        if (href.startsWith('http') && href.indexOf(window.location.hostname) === -1) {
            return;
        }

        if ($(this).attr('download') ||
            $(this).hasClass('btn-validar-export') ||
            $(this).hasClass('btn-generate-pdf') ||
            $(this).hasClass('no-transition') ||
            /(exportar|descargar|generar_planilla|generar_constancia|generar_articulo|excel|pdf)/i.test(href) ||
            /\.(xlsx|xls|pdf|csv|zip|tar|gz)$/i.test(href)) {
            return;
        }

        if (window._formModificado) {
            e.preventDefault();
            window.asicConfirm('Tiene cambios sin guardar en el formulario. ¿Desea salir sin guardar?', {
                titulo: 'Cambios sin guardar',
                textoConfirmar: 'Salir sin guardar',
                textoCancelar: 'Seguir editando',
                peligro: true
            }).then(function(ok) {
                if (!ok) return;
                window._formModificado = false;
                showOverlay();
                setTimeout(function() {
                    window.location.href = href;
                }, 300);
                setTimeout(function() {
                    hideOverlay();
                }, 1500);
            });
            return;
        }

        e.preventDefault();
        showOverlay();
        setTimeout(function() {
            window.location.href = href;
        }, 300);

        setTimeout(function() {
            hideOverlay();
        }, 1500);
    });
}

function inicializarBotonesExportar() {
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

document.addEventListener('DOMContentLoaded', function() {
    initPlugins();
    gestionarNotificaciones(true);
    setInterval(() => { if (!document.hidden) gestionarNotificaciones(true); }, 300000);
    inicializarTransicionOverlay();
    inicializarBotonesExportar();
});

window.actualizarBadgesGlobales = function(accion, valorExacto) {
    const badges = document.querySelectorAll('.badge-counter');
    let valorFinal = 0;
    badges.forEach(badge => {
        let val = parseInt(badge.textContent || '0', 10) || 0;
        if (typeof valorExacto === 'number') val = Math.max(0, valorExacto);
        else if (accion === 'limpiar') val = 0;
        else if (accion === 'sumar') val += 1;
        else if (accion === 'restar' && val > 0) val -= 1;
        badge.textContent = val;
        badge.style.display = val > 0 ? 'inline-block' : 'none';
        valorFinal = val;
    });
    const conteoFlotante = document.getElementById('conteo-flotante');
    if (conteoFlotante) conteoFlotante.textContent = valorFinal;
    sessionStorage.setItem('last_notif_count', String(valorFinal));
    gestionarNotificaciones(false);
};

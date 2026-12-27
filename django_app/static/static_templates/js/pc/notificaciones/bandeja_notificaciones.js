(function() {
    console.log("[ASIC] Módulo de Notificaciones: Cargado.");

    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }

    function obtenerCsrfToken() {
        return window.CSRF_TOKEN ||
               document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') ||
               document.querySelector('[name=csrfmiddlewaretoken]')?.value ||
               getCookie('csrftoken') ||
               '';
    }

    function enviarPeticion(url) {
        const csrfToken = obtenerCsrfToken();
        const headers = {
            'Content-Type': 'application/json',
            'X-Requested-With': 'XMLHttpRequest'
        };
        if (csrfToken) {
            headers['X-CSRFToken'] = csrfToken;
        }
        return fetch(url, {
            method: 'POST',
            headers: headers
        });
    }

    function actualizarContadorLocal(tipo, valorExacto) {
        const badge = document.getElementById('counter-badge');
        if (!badge) return;
        let num = parseInt(badge.innerText) || 0;

        if (typeof valorExacto === 'number') num = Math.max(0, valorExacto);
        else if (tipo === 'limpiar') num = 0;
        else if (tipo === 'sumar') num = num + 1;
        else num = Math.max(0, num - 1);

        badge.innerText = num + " nuevas";
    }

    window.marcarUna = function(btn) {
        const url = btn.dataset.url;
        const item = btn.closest('.notification-item');
        const eraNoLeida = Boolean(item && item.classList.contains('unread'));

        if (eraNoLeida) {
            item.classList.remove('unread');
            const dot = item.querySelector('.unread-dot');
            if (dot) dot.remove();

            actualizarContadorLocal('restar');

            if(typeof window.actualizarBadgesGlobales === 'function') {
                window.actualizarBadgesGlobales('restar');
            }
        }

        const revertir = () => {
            if (eraNoLeida && item) {
                item.classList.add('unread');
                const titulo = item.querySelector('.titulo');
                if (titulo && !item.querySelector('.unread-dot')) {
                    const span = document.createElement('span');
                    span.className = 'unread-dot';
                    span.title = 'Sin leer';
                    titulo.appendChild(span);
                }
                actualizarContadorLocal('sumar');
                if (typeof window.actualizarBadgesGlobales === 'function') {
                    window.actualizarBadgesGlobales('sumar');
                }
            }
            mostrarError("No se pudo marcar la notificación como leída.");
        };

        enviarPeticion(url)
            .then(async res => {
                if (!res.ok) {
                    revertir();
                    return;
                }
                const data = await res.json().catch(() => ({}));
                if (typeof data.restantes_sin_leer === 'number') {
                    actualizarContadorLocal('exacto', data.restantes_sin_leer);
                    if (typeof window.actualizarBadgesGlobales === 'function') {
                        window.actualizarBadgesGlobales('exacto', data.restantes_sin_leer);
                    }
                }
            })
            .catch(err => {
                console.error("Error al marcar como leída:", err);
                revertir();
            });
    };

    function mostrarError(mensaje) {
        if (window.showToast) {
            window.showToast('error', 'Atención', mensaje, 3500);
        } else if (typeof Swal !== 'undefined') {
            Swal.fire({
                toast: true,
                position: 'top-end',
                title: 'Atención',
                text: mensaje,
                icon: 'error',
                showConfirmButton: false,
                timer: 3500,
                timerProgressBar: true
            });
        } else {
            console.error(mensaje);
        }
    }

    window.borrarUna = function(btn) {
        const url = btn.dataset.url;
        const item = btn.closest('.notification-item');
        if (!item) return;

        const ejecutarBorrado = () => {
            enviarPeticion(url).then(async res => {
                if (res.ok) {
                    const data = await res.json().catch(() => ({}));
                    item.style.opacity = '0';
                    item.style.transform = 'translateX(50px)';
                    setTimeout(() => {
                        item.remove();
                        const notiList = document.getElementById('notiList');
                        if (notiList && !notiList.querySelector('.notification-item')) {
                            notiList.innerHTML = '<div class="empty-state"><div style="font-size:2rem;"><i class="fas fa-bell-slash"></i></div>No hay notificaciones nuevas</div>';
                        }
                    }, 300);

                    if (typeof data.restantes_sin_leer === 'number') {
                        actualizarContadorLocal('exacto', data.restantes_sin_leer);
                        if (typeof window.actualizarBadgesGlobales === 'function') {
                            window.actualizarBadgesGlobales('exacto', data.restantes_sin_leer);
                        }
                    } else if (item.classList.contains('unread')) {
                        actualizarContadorLocal('restar');
                        if (typeof window.actualizarBadgesGlobales === 'function') {
                            window.actualizarBadgesGlobales('restar');
                        }
                    }

                    if (typeof Swal !== 'undefined') {
                        const Toast = Swal.mixin({
                            toast: true,
                            position: 'top-end',
                            showConfirmButton: false,
                            timer: 2000
                        });
                        Toast.fire({ icon: 'success', title: 'Notificación eliminada' });
                    }
                } else {
                    mostrarError("No se pudo eliminar la notificación.");
                }
            }).catch(err => {
                console.error("Error al borrar:", err);
                mostrarError("Error de conexión al procesar la solicitud.");
            });
        };

        if (typeof Swal !== 'undefined') {
            Swal.fire({
                title: '¿Eliminar notificación?',
                text: 'Esta acción descartará esta notificación de la lista.',
                icon: 'warning',
                showCancelButton: true,
                confirmButtonColor: '#e74c3c',
                cancelButtonColor: '#475569',
                confirmButtonText: '<i class="fas fa-trash-alt mr-1"></i> Sí, eliminar',
                cancelButtonText: 'Cancelar',
                customClass: {
                    popup: 'cosmic-swal-popup'
                }
            }).then((result) => {
                if (result.isConfirmed) {
                    ejecutarBorrado();
                }
            });
        } else {
            window.asicConfirm("¿Borrar esta notificación?").then((ok) => {
                if (ok) ejecutarBorrado();
            });
        }
    };

    window.accionGlobal = function(btn, tipo) {
        const url = btn.dataset.url;
        const items = document.querySelectorAll('.notification-item');
        if (items.length === 0) return;

        const ejecutarAccion = () => {
            enviarPeticion(url).then(async res => {
                if (res.ok) {
                    const data = await res.json().catch(() => ({}));
                    if (tipo === 'borrar') {
                        const aBorrar = Array.from(items).filter(i => (i.dataset.tipo || '') !== 'seguridad');
                        aBorrar.forEach(i => { i.style.opacity = '0'; i.style.transform = 'scale(0.9)'; });
                        setTimeout(() => {
                            aBorrar.forEach(i => i.remove());
                            const notiList = document.getElementById('notiList');
                            if (notiList && !notiList.querySelector('.notification-item')) {
                                notiList.innerHTML = '<div class="empty-state"><div style="font-size:2rem;"><i class="fas fa-bell-slash"></i></div>No hay notificaciones nuevas</div>';
                            }
                            const restantes = typeof data.restantes_sin_leer === 'number' ? data.restantes_sin_leer : 0;
                            actualizarContadorLocal('exacto', restantes);
                            if (typeof window.actualizarBadgesGlobales === 'function') {
                                window.actualizarBadgesGlobales('exacto', restantes);
                            }
                        }, 300);

                        const tituloToast = (data.preservadas_seguridad || 0) > 0
                            ? 'Notificaciones limpiadas (se conservaron las alertas de seguridad)'
                            : 'Todas las notificaciones eliminadas';
                        if (typeof Swal !== 'undefined') {
                            const Toast = Swal.mixin({
                                toast: true,
                                position: 'top-end',
                                showConfirmButton: false,
                                timer: 3000
                            });
                            Toast.fire({ icon: 'success', title: tituloToast });
                        }
                    } else {
                        items.forEach(i => {
                            i.classList.remove('unread');
                            const dot = i.querySelector('.unread-dot'); if (dot) dot.remove();
                        });
                        actualizarContadorLocal('limpiar');

                        if (typeof Swal !== 'undefined') {
                            const Toast = Swal.mixin({
                                toast: true,
                                position: 'top-end',
                                showConfirmButton: false,
                                timer: 2000,
                                background: '#140c2e',
                                color: '#f8fafc'
                            });
                            Toast.fire({ icon: 'info', title: 'Notificaciones marcadas como leídas' });
                        }
                        if (typeof window.actualizarBadgesGlobales === 'function') {
                            window.actualizarBadgesGlobales('limpiar');
                        }
                    }
                } else {
                    mostrarError("No se pudo procesar la solicitud en el servidor.");
                }
            }).catch(err => {
                console.error("Error en accionGlobal:", err);
                mostrarError("Error de comunicación con el servidor.");
            });
        };

        if (tipo === 'borrar') {
            if (typeof Swal !== 'undefined') {
                Swal.fire({
                    title: '¿Borrar todo el historial?',
                    text: 'Se eliminarán todas las notificaciones registradas permanentemente.',
                    icon: 'warning',
                    showCancelButton: true,
                    confirmButtonColor: '#e74c3c',
                    cancelButtonColor: '#475569',
                    confirmButtonText: '<i class="fas fa-trash-alt mr-1"></i> Sí, borrar todas',
                    cancelButtonText: 'Cancelar',
                    customClass: {
                        popup: 'cosmic-swal-popup'
                    }
                }).then((result) => {
                    if (result.isConfirmed) {
                        ejecutarAccion();
                    }
                });
            } else {
                window.asicConfirm("¿Borrar TODAS las notificaciones?").then((ok) => {
                    if (ok) ejecutarAccion();
                });
            }
        } else {
            ejecutarAccion();
        }
    };

    window.verDetalles = function(id) {
        const el = document.getElementById('detalles-' + id);
        if(!el) return;

        document.querySelectorAll('.detalles.show').forEach(d => {
            if(d !== el) { d.classList.remove('show'); d.style.display='none'; }
        });

        if(el.classList.contains('show')) {
            el.classList.remove('show');
            el.style.display = 'none';
        } else {
            el.classList.add('show');
            el.style.display = 'block';

            const parentItem = el.closest('.notification-item');
            if(parentItem) parentItem.style.containIntrinsicSize = 'auto';
        }
    };

    window.copiar = function(txt) {
        if(navigator.clipboard) {
            navigator.clipboard.writeText(txt).then(() => {
                if (typeof Swal !== 'undefined') {
                    const Toast = Swal.mixin({
                        toast: true,
                        position: 'top-end',
                        showConfirmButton: false,
                        timer: 1800
                    });
                    Toast.fire({ icon: 'success', title: `Cédula ${txt} copiada` });
                }
            }).catch(() => fallbackCopiar(txt));
        } else {
            fallbackCopiar(txt);
        }
    };

    function fallbackCopiar(txt) {
        if (typeof Swal !== 'undefined') {
            Swal.fire({
                title: 'Cédula de Identidad',
                input: 'text',
                inputValue: txt,
                confirmButtonText: 'Listo'
            });
        } else {
            window.asicPrompt("Copia manualmente:", txt, { titulo: 'Cédula de Identidad' });
        }
    }

})();

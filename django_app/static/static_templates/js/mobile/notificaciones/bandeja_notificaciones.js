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

    async function enviarRequestJson(url) {
        try {
            const csrfToken = obtenerCsrfToken();
            const headers = {
                'Content-Type': 'application/json',
                'X-Requested-With': 'XMLHttpRequest'
            };
            if (csrfToken) {
                headers['X-CSRFToken'] = csrfToken;
            }
            const response = await fetch(url, {
                method: 'POST',
                headers: headers
            });
            if (!response.ok) return { ok: false, data: {} };
            const data = await response.json().catch(() => ({}));
            return { ok: true, data };
        } catch (error) {
            console.error("Error de red:", error);
            return { ok: false, data: {} };
        }
    }

    async function enviarRequest(url) {
        const res = await enviarRequestJson(url);
        return res.ok;
    }

    function actualizarContador(accion, valorExacto) {
        const badge = document.getElementById('contador-header');
        let num = badge ? (parseInt(badge.innerText, 10) || 0) : 0;

        if (typeof valorExacto === 'number') {
            num = Math.max(0, valorExacto);
        } else if (accion === 'restar') {
            num = Math.max(0, num - 1);
        } else if (accion === 'sumar') {
            num = num + 1;
        } else if (accion === 'cero' || accion === 'limpiar') {
            num = 0;
        }

        if (badge) {
            badge.innerText = num;
            badge.style.display = (num > 0) ? 'inline-block' : 'none';
        }
        if (typeof window.actualizarBadgesGlobales === 'function') {
            window.actualizarBadgesGlobales('exacto', num);
        }
    }

    function mostrarAlertaMobile(titulo, mensaje, icono = 'info') {
        if (window.showToast) {
            window.showToast(icono, titulo, mensaje, 3000);
        } else if (typeof Swal !== 'undefined') {
            Swal.fire({
                toast: true,
                position: 'top-end',
                title: titulo,
                text: mensaje,
                icon: icono,
                showConfirmButton: false,
                timer: 3000,
                timerProgressBar: true
            });
        } else {
            console.error(titulo, mensaje);
        }
    }

    function procesarNotificacion(url, id, tipo) {
        const card = document.getElementById('noti-' + id);
        if (!card) return;

        const ejecutarAccion = () => {
            const eraNoLeida = card.classList.contains('unread');
            if (tipo === 'leer') {
                if (eraNoLeida) {
                    card.classList.remove('unread');
                    actualizarContador('restar');
                }
            } else if (tipo === 'borrar') {
                card.classList.add('slide-out-left');
                if (eraNoLeida) {
                    actualizarContador('restar');
                }
            }

            enviarRequestJson(url).then(({ ok, data }) => {
                if (ok) {
                    if (typeof data.restantes_sin_leer === 'number') {
                        actualizarContador('exacto', data.restantes_sin_leer);
                    }
                    if (tipo === 'borrar') {
                        setTimeout(() => {
                            card.remove();
                            verificarVacio();
                        }, 300);
                    }
                } else {
                    if (eraNoLeida) actualizarContador('sumar');
                    if (tipo === 'leer') {
                        card.classList.add('unread');
                    } else if (tipo === 'borrar') {
                        card.classList.remove('slide-out-left');
                        mostrarAlertaMobile('Error', 'No se pudo eliminar la notificación.', 'error');
                    }
                }
            });
        };

        if (tipo === 'borrar') {
            if (typeof Swal !== 'undefined') {
                Swal.fire({
                    title: '¿Eliminar notificación?',
                    text: 'Esta alerta será descartada.',
                    icon: 'warning',
                    showCancelButton: true,
                    confirmButtonColor: '#FF453A',
                    cancelButtonColor: '#2C2C2E',
                    confirmButtonText: 'Eliminar',
                    cancelButtonText: 'Cancelar',
                    reverseButtons: true,
                    customClass: { popup: 'ios-swal-popup' }
                }).then((result) => {
                    if (result.isConfirmed) {
                        ejecutarAccion();
                    }
                });
            } else {
                window.asicConfirm('¿Estás seguro de eliminar esta notificación?').then((ok) => {
                    if (ok) ejecutarAccion();
                });
            }
        } else {
            ejecutarAccion();
        }
    }

    function accionMasiva(url, tipo) {
        const cards = document.querySelectorAll('.ios-card');
        if (cards.length === 0) return;

        const ejecutarMasivo = () => {
            enviarRequestJson(url).then(({ ok, data }) => {
                if (ok) {
                    if (tipo === 'borrar') {
                        const aBorrar = Array.from(cards).filter(c => (c.dataset.tipo || '') !== 'seguridad');
                        aBorrar.forEach((c, i) => {
                            setTimeout(() => c.classList.add('slide-out-left'), i * 40);
                        });
                        setTimeout(() => {
                            aBorrar.forEach(c => c.remove());
                            verificarVacio();
                            const restantes = typeof data.restantes_sin_leer === 'number' ? data.restantes_sin_leer : 0;
                            actualizarContador('exacto', restantes);
                            if ((data.preservadas_seguridad || 0) > 0) {
                                mostrarAlertaMobile('Alertas conservadas', 'Se preservaron las notificaciones críticas de seguridad.', 'info');
                            }
                        }, aBorrar.length * 40 + 300);

                    } else if (tipo === 'leer') {
                        cards.forEach(c => c.classList.remove('unread'));
                        actualizarContador('cero');
                    }
                } else {
                    mostrarAlertaMobile('Error', 'No se pudo procesar la solicitud.', 'error');
                }
            });
        };

        if (tipo === 'borrar') {
            if (typeof Swal !== 'undefined') {
                Swal.fire({
                    title: '¿Borrar todo el historial?',
                    text: 'Se eliminarán todas las notificaciones registradas permanentemente.',
                    icon: 'warning',
                    showCancelButton: true,
                    confirmButtonColor: '#FF453A',
                    cancelButtonColor: '#2C2C2E',
                    confirmButtonText: 'Borrar todo',
                    cancelButtonText: 'Cancelar',
                    reverseButtons: true,
                    customClass: { popup: 'ios-swal-popup' }
                }).then((result) => {
                    if (result.isConfirmed) {
                        ejecutarMasivo();
                    }
                });
            } else {
                window.asicConfirm('¿Borrar TODO el historial de notificaciones?').then((ok) => {
                    if (ok) ejecutarMasivo();
                });
            }
        } else {
            ejecutarMasivo();
        }
    }

    function verDetalles(id) {
        const box = document.getElementById('detalles-' + id);
        if (box.style.display === 'block') box.style.display = 'none';
        else box.style.display = 'block';
    }

    function copiar(texto) {
        if (navigator.clipboard) {
            navigator.clipboard.writeText(texto).then(() => {
                if (typeof Swal !== 'undefined') {
                    Swal.fire({
                        toast: true,
                        position: 'top',
                        icon: 'success',
                        title: `CI ${texto} copiada`,
                        showConfirmButton: false,
                        timer: 1600
                    });
                }
            }).catch(() => fallbackCopiarMobile(texto));
        } else {
            fallbackCopiarMobile(texto);
        }
    }

    function fallbackCopiarMobile(texto) {
        if (typeof Swal !== 'undefined') {
            Swal.fire({
                title: 'Cédula de Identidad',
                input: 'text',
                inputValue: texto,
                confirmButtonText: 'Listo',
                customClass: { popup: 'ios-swal-popup' }
            });
        } else {
            window.asicPrompt('Copia manual:', texto, { titulo: 'Cédula de Identidad' });
        }
    }

    function verificarVacio() {
        const container = document.getElementById('contenedor-lista');

        if (container.querySelectorAll('.ios-card').length === 0) {
            container.innerHTML = `
                <div class="empty-screen">
                    <i class="fas fa-check-circle" style="font-size:40px; margin-bottom:15px; opacity:0.3; color:var(--accent-green);"></i>
                    <h3>Al día</h3>
                </div>`;
        }
    }

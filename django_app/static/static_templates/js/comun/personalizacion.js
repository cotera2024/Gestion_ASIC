document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('form-preferencias');
    if (!form) return;
    const estado = document.getElementById('estado-guardado');
    const raiz = document.documentElement;

    const TAMANO_MAXIMO = 8 * 1024 * 1024;
    const EXTENSIONES = /\.(jpe?g|png|webp|avif)$/i;

    function avisar(texto, esError) {
        estado.textContent = texto;
        estado.classList.toggle('con-error', Boolean(esError));
    }

    function vistaPrevia() {
        raiz.dataset.modo = form.elements.modo.value;
        raiz.dataset.paleta = form.elements.paleta.value;
        if (form.elements.esquinas) raiz.dataset.esquinas = form.elements.esquinas.value;
        if (form.elements.escala_texto) raiz.dataset.escala = form.elements.escala_texto.value;
        if (form.elements.alto_contraste) {
            raiz.dataset.contraste = form.elements.alto_contraste.checked ? 'alto' : 'normal';
        }
        raiz.dataset.animaciones = form.elements.reducir_animaciones.checked ? 'reducidas' : 'normales';
        window.ASIC_SIN_SONIDO = !form.elements.sonido.checked;
        if (typeof window.asicAplicarModo === 'function') window.asicAplicarModo();
    }

    form.addEventListener('change', async (evento) => {
        const cambiaDistribucion = evento.target.name.startsWith('distribucion');
        vistaPrevia();
        avisar('Guardando...');
        try {
            const respuesta = await fetch(form.action, {
                method: 'POST',
                headers: { 'X-Requested-With': 'XMLHttpRequest' },
                body: new FormData(form),
            });
            const datos = await respuesta.json();
            if (!datos.ok) {
                avisar(datos.mensaje || 'No se pudo guardar.', true);
                return;
            }
            avisar('Guardado');

            if (cambiaDistribucion) window.location.reload();
        } catch (error) {
            avisar('No se pudo guardar. Revise la conexión e intente de nuevo.', true);
        }
    });

    document.querySelectorAll('.form-imagen').forEach((formImagen) => {
        const entrada = formImagen.querySelector('input[type="file"]');
        const boton = formImagen.querySelector('.btn-subir');
        const botonRestaurar = formImagen.querySelector('.btn-restaurar-fondo');
        const error = formImagen.querySelector('.error-imagen');
        const previa = formImagen.querySelector('.previa-imagen');
        const etiquetaArchivo = formImagen.querySelector('.archivo-selector span');
        const textoOriginal = etiquetaArchivo ? etiquetaArchivo.textContent : '';
        let objectUrlActual = null;

        entrada.addEventListener('change', () => {
            const archivo = entrada.files[0];
            let mensaje = '';
            if (archivo && !EXTENSIONES.test(archivo.name)) mensaje = 'Formato no admitido. Use JPG, PNG, WEBP o AVIF.';
            else if (archivo && archivo.size > TAMANO_MAXIMO) mensaje = 'La imagen no debe superar los 8 MB.';
            error.textContent = mensaje;
            boton.disabled = !archivo || Boolean(mensaje);
            if (etiquetaArchivo) {
                etiquetaArchivo.textContent = archivo ? archivo.name : textoOriginal;
            }
            if (archivo && !mensaje) {
                if (objectUrlActual) URL.revokeObjectURL(objectUrlActual);
                objectUrlActual = URL.createObjectURL(archivo);
                previa.src = objectUrlActual;
            }
        });

        if (botonRestaurar) {
            botonRestaurar.addEventListener('click', () => {
                if (entrada) entrada.value = '';
                if (objectUrlActual) {
                    URL.revokeObjectURL(objectUrlActual);
                    objectUrlActual = null;
                }
                if (error) error.textContent = '';
            });
        }
    });

    const formRestablecer = document.getElementById('form-restablecer-todo');
    if (formRestablecer) {
        formRestablecer.addEventListener('submit', (evento) => {
            const mensaje = '¿Deseas restablecer toda tu personalización (tema, paleta, esquinas, tamaño de texto, alto contraste, pantalla de inicio y fondos propios) a los valores de fábrica?';
            if (typeof Swal !== 'undefined') {
                evento.preventDefault();
                Swal.fire({
                    icon: 'warning',
                    title: 'Restablecer personalización',
                    text: mensaje,
                    showCancelButton: true,
                    confirmButtonText: 'Sí, restablecer',
                    cancelButtonText: 'Cancelar',
                    confirmButtonColor: '#b91c1c',
                }).then((res) => {
                    if (res.isConfirmed) formRestablecer.submit();
                });
            } else if (!window.confirm(mensaje)) {
                evento.preventDefault();
            }
        });
    }
});

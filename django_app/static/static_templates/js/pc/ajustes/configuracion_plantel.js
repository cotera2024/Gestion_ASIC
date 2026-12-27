function setupPreview(inputId, imgId) {
    const input = document.getElementById(inputId);
    const img = document.getElementById(imgId);
    const rawField = inputId.replace('id_', '');
    const nameEl = document.getElementById(`name_${rawField}`);
    if(input && img) {
        input.addEventListener('change', function(e) {
            const file = e.target.files[0];
            if (file) {
                if (file.size > 8 * 1024 * 1024) {
                    if (window.showToast) {
                        window.showToast('warning', 'Archivo muy grande', 'El archivo no debe exceder 8 MB.', 3500);
                    } else {
                        alert('El archivo no debe exceder 8 MB.');
                    }
                    input.value = '';
                    return;
                }
                const limpiarHidden = document.getElementById(`limpiar_${rawField}`);
                if (limpiarHidden) limpiarHidden.value = '0';
                const btnQuitar = document.querySelector(`.btn-limpiar-logo[data-field="${rawField}"]`);
                if (btnQuitar) btnQuitar.classList.remove('d-none');
                const reader = new FileReader();
                reader.onload = function(e) {
                    img.src = e.target.result;
                    img.classList.add('preview-active');
                    if (nameEl) {
                        const sizeKB = (file.size / 1024).toFixed(1);
                        nameEl.textContent = `${file.name} (${sizeKB} KB)`;
                        nameEl.className = 'text-success font-weight-bold d-block mt-1';
                    }
                }
                reader.readAsDataURL(file);
            }
        });
    }
}

document.addEventListener('DOMContentLoaded', () => {
    ['logo_izq', 'logo_centro', 'logo_der'].forEach(field => {
        setupPreview(`id_${field}`, `preview_${field}`);
    });

    document.querySelectorAll('.btn-limpiar-logo').forEach(btn => {
        btn.addEventListener('click', () => {
            const field = btn.dataset.field;
            const preview = document.getElementById(btn.dataset.preview);
            const input = document.getElementById(`id_${field}`);
            const hidden = document.getElementById(`limpiar_${field}`);
            const nameEl = document.getElementById(`name_${field}`);
            if (input) input.value = '';
            if (hidden) hidden.value = '1';
            if (preview) {
                preview.removeAttribute('src');
                preview.classList.remove('preview-active');
            }
            if (nameEl) {
                nameEl.textContent = 'Logo marcado para eliminar al guardar.';
                nameEl.className = 'text-warning font-weight-bold d-block mt-1';
            }
            btn.classList.add('d-none');
        });
    });
});

(function(){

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

    const normalizarTexto = (txt) => String(txt || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');

    const buscador = document.getElementById('buscarCargo');
    if (buscador) {
        buscador.addEventListener('input', function() {
            const value = normalizarTexto(this.value.trim());
            const items = document.querySelectorAll('.cargo-item');
            items.forEach(item => {
                const text = normalizarTexto(item.getAttribute('data-nombre'));
                item.style.display = (!value || text.indexOf(value) > -1) ? 'flex' : 'none';
            });
        });
    }

    const checkAll = document.getElementById('checkAll');
    if (checkAll) {
        checkAll.addEventListener('change', function() {
            let isChecked = this.checked;
            let visibleItems = Array.from(document.querySelectorAll('.cargo-item')).filter(el => el.style.display !== 'none');

            visibleItems.forEach(row => {
                row.querySelector('.cargo-checkbox').checked = isChecked;
            });
        });
    }

    const btn = document.getElementById('btnAplicarSueldo');

    if (btn) {
        btn.addEventListener('click', function() {
            const checkedEls = Array.from(document.querySelectorAll('.cargo-checkbox:checked'));
            const sueldoInput = document.getElementById('sueldoGlobal');
            const sueldoVal = sueldoInput.value;
            const toastArea = document.getElementById('toastArea');

            toastArea.innerHTML = '';
            if (checkedEls.length === 0) {
                toastArea.innerHTML = '<span class="text-danger fw-bold"><i class="fas fa-exclamation-circle me-1"></i> Selecciona al menos un cargo.</span>';
                return;
            }
            if (!sueldoVal || sueldoVal < 0) {
                toastArea.innerHTML = '<span class="text-danger fw-bold"><i class="fas fa-exclamation-circle me-1"></i> Ingresa un monto válido.</span>';
                return;
            }

            const originalText = btn.innerHTML;
            btn.disabled = true;
            btn.innerHTML = '<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> Guardando...';

            const formData = new FormData();
            checkedEls.forEach(el => formData.append('cargo_ids[]', el.dataset.cargoId));
            formData.append('sueldo', sueldoVal);

            fetch(window.URL_ASIGNAR_SUELDO, {
                method: 'POST',
                headers: {'X-CSRFToken': obtenerCsrfToken()},
                body: formData
            })
            .then(response => response.json())
            .then(data => {
                if (data.ok) {

                    const formattedSueldo = parseFloat(sueldoVal).toFixed(2);

                    checkedEls.forEach(el => {
                        const cargoId = el.dataset.cargoId;

                        const displayEl = document.getElementById(`display-sueldo-${cargoId}`);
                        if(displayEl) displayEl.textContent = formattedSueldo;

                        const row = document.getElementById(`row-cargo-${cargoId}`);
                        row.classList.remove('updated-row');
                        void row.offsetWidth;
                        row.classList.add('updated-row');

                        el.checked = false;
                    });

                    document.getElementById('checkAll').checked = false;
                    sueldoInput.value = '';
                    toastArea.innerHTML = '';
                    const spanOk = document.createElement('span');
                    spanOk.className = 'text-success fw-bold';
                    spanOk.innerHTML = '<i class="fas fa-check-circle me-1"></i> ';
                    spanOk.appendChild(document.createTextNode(`Se actualizaron ${data.updated} cargo(s) correctamente.`));
                    toastArea.appendChild(spanOk);
                } else {
                    toastArea.innerHTML = '';
                    const spanErr = document.createElement('span');
                    spanErr.className = 'text-danger fw-bold';
                    spanErr.textContent = `Error: ${data.error || 'No se pudo actualizar.'}`;
                    toastArea.appendChild(spanErr);
                }
            })
            .catch(error => {
                console.error('Error:', error);
                toastArea.innerHTML = '<span class="text-danger fw-bold">Error de conexión.</span>';
            })
            .finally(() => {
                btn.disabled = false;
                btn.innerHTML = originalText;

                setTimeout(() => { toastArea.innerHTML = ''; }, 4000);
            });
        });
    }

})();

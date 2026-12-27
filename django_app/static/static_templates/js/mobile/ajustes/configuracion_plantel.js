function previewImage(input, imgId) {
    if (input.files && input.files[0]) {
        var file = input.files[0];
        if (file.size > 8 * 1024 * 1024) {
            if (typeof Swal !== 'undefined') {
                Swal.fire({
                    icon: 'warning',
                    title: 'Archivo muy grande',
                    text: 'El logo no debe exceder 8 MB.',
                    confirmButtonColor: '#2563eb'
                });
            } else {
                alert('El logo no debe exceder 8 MB.');
            }
            input.value = '';
            return;
        }

        var fieldName = (input.id || '').replace('id_', '');
        var hiddenLimpiar = document.getElementById('limpiar_' + fieldName);
        if (hiddenLimpiar) hiddenLimpiar.value = '0';
        var btnQuitar = document.querySelector('.btn-limpiar-logo[data-field="' + fieldName + '"]');
        if (btnQuitar) btnQuitar.classList.remove('d-none');

        var nameEl = document.getElementById('name_' + imgId);
        var reader = new FileReader();
        reader.onload = function(e) {
            var img = document.getElementById(imgId);
            if (img) img.src = e.target.result;
            if (nameEl) {
                var sizeKB = (file.size / 1024).toFixed(1);
                nameEl.textContent = file.name + ' (' + sizeKB + ' KB)';
                nameEl.className = 'text-success font-weight-bold d-block mt-1';
            }
        };
        reader.readAsDataURL(file);
    }
}

document.addEventListener("DOMContentLoaded", function () {

    document.querySelectorAll('.inst-btn-pick-logo').forEach(function (btn) {
        btn.addEventListener('click', function (e) {
            e.preventDefault();
            var inputId = this.getAttribute('data-input-id');
            var input = document.getElementById(inputId);
            if (input) {
                input.click();
            }
        });
    });

    document.querySelectorAll('.btn-limpiar-logo').forEach(function (btn) {
        btn.addEventListener('click', function (e) {
            e.preventDefault();
            var field = this.getAttribute('data-field');
            var previewId = this.getAttribute('data-preview');
            var defaultSrc = this.getAttribute('data-default-src');
            var input = document.getElementById('id_' + field);
            var hidden = document.getElementById('limpiar_' + field);
            var preview = document.getElementById(previewId);
            var nameEl = document.getElementById('name_' + previewId);
            if (input) input.value = '';
            if (hidden) hidden.value = '1';
            if (preview && defaultSrc) preview.src = defaultSrc;
            if (nameEl) {
                nameEl.textContent = 'Se eliminará al guardar.';
                nameEl.className = 'text-warning font-weight-bold d-block mt-1';
            }
            this.classList.add('d-none');
        });
    });

    var contadorEl = document.getElementById('contadorSeleccionados');
    var checkAll = document.getElementById('checkAll');
    var cargoCards = document.querySelectorAll('.cargo-mobile-card');

    function actualizarContador() {
        var checkedCount = document.querySelectorAll('.cargo-checkbox:checked').length;
        if (contadorEl) {
            contadorEl.textContent = checkedCount + ' seleccionado' + (checkedCount === 1 ? '' : 's');
        }
    }

    cargoCards.forEach(function (card) {
        card.addEventListener('click', function (e) {
            if (e.target.tagName.toLowerCase() === 'input') return;
            var cb = card.querySelector('.cargo-checkbox');
            if (cb) {
                cb.checked = !cb.checked;
                card.classList.toggle('is-checked', cb.checked);
                actualizarContador();
            }
        });
    });

    document.querySelectorAll('.cargo-checkbox').forEach(function (cb) {
        cb.addEventListener('change', function () {
            var card = this.closest('.cargo-mobile-card');
            if (card) {
                card.classList.toggle('is-checked', this.checked);
            }
            actualizarContador();
        });
    });

    if (checkAll) {
        checkAll.addEventListener('change', function () {
            var isChecked = this.checked;
            document.querySelectorAll('.cargo-mobile-card').forEach(function (card) {
                if (card.style.display !== 'none') {
                    var cb = card.querySelector('.cargo-checkbox');
                    if (cb) {
                        cb.checked = isChecked;
                        card.classList.toggle('is-checked', isChecked);
                    }
                }
            });
            actualizarContador();
        });
    }

    function normalizarTextoMob(txt) {
        return String(txt || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    }

    var buscador = document.getElementById('buscarCargo');
    if (buscador) {
        buscador.addEventListener('input', function () {
            var value = normalizarTextoMob(this.value.trim());
            document.querySelectorAll('.cargo-mobile-card').forEach(function (card) {
                var text = normalizarTextoMob(card.getAttribute('data-nombre') || '');
                card.style.display = (!value || text.indexOf(value) > -1) ? 'flex' : 'none';
            });
        });
    }

    var btnAplicar = document.getElementById('btnAplicarSueldo');
    if (btnAplicar) {
        btnAplicar.addEventListener('click', function () {
            var checkedEls = Array.from(document.querySelectorAll('.cargo-checkbox:checked'));
            var sueldoInput = document.getElementById('sueldoGlobal');
            var sueldoVal = sueldoInput ? sueldoInput.value : '';
            var toastArea = document.getElementById('toastArea');

            if (toastArea) toastArea.innerHTML = '';

            if (checkedEls.length === 0) {
                if (toastArea) {
                    toastArea.innerHTML = '<span class="text-danger font-weight-bold d-block mt-2"><i class="fas fa-exclamation-circle mr-1"></i> Selecciona al menos un cargo.</span>';
                }
                return;
            }

            if (!sueldoVal || parseFloat(sueldoVal) < 0) {
                if (toastArea) {
                    toastArea.innerHTML = '<span class="text-danger font-weight-bold d-block mt-2"><i class="fas fa-exclamation-circle mr-1"></i> Ingrese un monto de sueldo válido.</span>';
                }
                if (sueldoInput) sueldoInput.focus();
                return;
            }

            var originalText = btnAplicar.innerHTML;
            btnAplicar.disabled = true;
            btnAplicar.innerHTML = '<span class="spinner-border spinner-border-sm mr-1"></span> Guardando...';

            var formData = new FormData();
            checkedEls.forEach(function (el) {
                formData.append('cargo_ids[]', el.dataset.cargoId);
            });
            formData.append('sueldo', sueldoVal);

            var csrfToken = window.CSRF_TOKEN ||
                document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') ||
                document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';

            fetch(window.URL_ASIGNAR_SUELDO, {
                method: 'POST',
                headers: { 'X-CSRFToken': csrfToken },
                body: formData
            })
            .then(function (res) { return res.json(); })
            .then(function (data) {
                if (data.ok) {
                    var formattedSueldo = parseFloat(sueldoVal).toFixed(2);
                    checkedEls.forEach(function (el) {
                        var cargoId = el.dataset.cargoId;
                        var displayEl = document.getElementById('display-sueldo-' + cargoId);
                        if (displayEl) displayEl.textContent = formattedSueldo;

                        var row = document.getElementById('row-cargo-' + cargoId);
                        if (row) {
                            row.classList.remove('updated-row', 'is-checked');
                            void row.offsetWidth;
                            row.classList.add('updated-row');
                        }
                        el.checked = false;
                    });

                    if (checkAll) checkAll.checked = false;
                    if (sueldoInput) sueldoInput.value = '';
                    actualizarContador();

                    if (toastArea) {
                        toastArea.innerHTML = '';
                        var spanOk = document.createElement('span');
                        spanOk.className = 'text-success font-weight-bold d-block mt-2';
                        spanOk.innerHTML = '<i class="fas fa-check-circle mr-1"></i> ';
                        spanOk.appendChild(document.createTextNode('Actualizados ' + data.updated + ' cargo(s).'));
                        toastArea.appendChild(spanOk);
                    }

                    if (navigator.vibrate) {
                        try { navigator.vibrate([15, 30, 15]); } catch (_) {}
                    }
                } else {
                    if (toastArea) {
                        toastArea.innerHTML = '';
                        var spanErr = document.createElement('span');
                        spanErr.className = 'text-danger font-weight-bold d-block mt-2';
                        spanErr.textContent = 'Error: ' + (data.error || 'No se pudo guardar.');
                        toastArea.appendChild(spanErr);
                    }
                }
            })
            .catch(function () {
                if (toastArea) {
                    toastArea.innerHTML = '<span class="text-danger font-weight-bold d-block mt-2">Error de conexión con el servidor.</span>';
                }
            })
            .finally(function () {
                btnAplicar.disabled = false;
                btnAplicar.innerHTML = originalText;
                setTimeout(function () {
                    if (toastArea) toastArea.innerHTML = '';
                }, 4000);
            });
        });
    }

    if (window.jQuery) {
        window.jQuery('#modalSueldoMasivo').on('shown.bs.modal', function () {
            window.jQuery('#main-content').css({ 'overflow': 'hidden', 'touch-action': 'none' });
        }).on('hidden.bs.modal', function () {
            window.jQuery('#main-content').css({ 'overflow': '', 'touch-action': '' });
        });
    }
});

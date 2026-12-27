let formularioPorGuardar = null;

document.querySelectorAll('[data-guardar]').forEach(function (boton) {
    boton.addEventListener('click', function () {
        formularioPorGuardar = document.getElementById(boton.dataset.guardar);
        $('#confirmModal').modal('show');
    });
});

document.getElementById('confirmSave').addEventListener('click', function () {
    $('#confirmModal').modal('hide');

    const modelo = document.getElementById('iaModelInput');
    if (modelo) modelo.disabled = false;
    if (formularioPorGuardar) formularioPorGuardar.submit();
});

function togglePassword(inputId) {
    const input = document.getElementById(inputId);
    if (input.type === "password") {
        input.type = "text";
    } else {
        input.type = "password";
    }
}

const fileInput = document.getElementById('realFileInput');
const fileLabel = document.getElementById('fileLabel');
const btnUpload = document.getElementById('btnUpload');
const dropZone = document.getElementById('dropZone');

if(fileInput) {
    fileInput.addEventListener('change', function(e) {
        if (this.files && this.files.length > 0) {
            fileLabel.innerHTML = `<span class="text-success">${this.files[0].name}</span>`;
            if (dropZone) {
                dropZone.style.borderColor = "var(--accent-success)";
                dropZone.style.background = "rgba(16, 185, 129, 0.1)";
            }
            if (btnUpload) {
                btnUpload.style.display = "inline-flex";
            }
        }
    });
}

if (dropZone && fileInput) {
    dropZone.addEventListener('click', function(e) {
        if (e.target !== fileInput) {
            fileInput.click();
        }
    });
}

function toggleZonaCambioJSON() {
    const form = document.getElementById('uploadJSONForm');
    const lbl = document.getElementById('lblBtnCambiar');
    if (!form) return;
    if (form.style.display === 'none' || form.style.display === '') {
        form.style.display = 'block';
        if (lbl) lbl.innerText = 'Cancelar Cambio';
    } else {
        form.style.display = 'none';
        if (lbl) lbl.innerText = 'Cambiar por otro JSON';
    }
}
window.toggleZonaCambioJSON = toggleZonaCambioJSON;

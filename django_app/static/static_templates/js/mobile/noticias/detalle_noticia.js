function updateFileName(input) {
    const label = document.getElementById('label-file');
    if (!label) return;

    // Se reconstruye con nodos DOM en lugar de innerHTML para evitar XSS con el nombre del archivo
    // y conservar siempre el span #text-file al cambiar de archivo más de una vez.
    const icono = document.createElement('i');
    const texto = document.createElement('span');
    texto.id = 'text-file';

    if (input.files && input.files[0]) {
        label.classList.add('has-file');
        icono.className = 'fas fa-check-circle';
        texto.textContent = input.files[0].name;
    } else {
        label.classList.remove('has-file');
        icono.className = 'fas fa-paperclip';
        texto.textContent = 'Adjuntar Foto/PDF';
    }

    label.replaceChildren(icono, document.createTextNode(' '), texto);
}

function toggleRespuesta(id) {
    const $form = $('#form-respuesta-' + id);
    if ($form.length) {
        $form.slideToggle(200, function() {
            if ($form.is(':visible')) {
                $form.find('input[name="nombre"]').focus();
            }
        });
    }
}

function verArchivo(url, tipo) {
    const container = document.getElementById('visor-body');
    if (!container) return;

    if (tipo === 'img') {
        container.innerHTML = `<img src="${url}" class="visor-img" alt="Foto">`;
    } else if (tipo === 'doc') {
        container.innerHTML = `<iframe src="${url}" class="visor-iframe" title="Documento"></iframe>`;
    }

    $('#modalVisor').modal('show');
}

    $(document).ready(function() {

        $('.modal-backdrop').remove();

        $('#modalVisor').removeClass('show').hide();
        $('body').removeClass('modal-open');

        $('#escudo-overlay').remove();
    });

    $('#modalVisor').on('hidden.bs.modal', function () {
        $('#visor-body').empty();
        $('.modal-backdrop').remove();
        $('body').removeClass('modal-open');
        $(this).hide();
    });

    $('#modalVisor').on('shown.bs.modal', function () {
        $('.modal-backdrop').not(':first').remove();
    });

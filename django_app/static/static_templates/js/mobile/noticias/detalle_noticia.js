function updateFileName(input) {
    const label = document.getElementById('label-file');
    const text = document.getElementById('text-file');

    if (input.files && input.files[0]) {
        text.textContent = input.files[0].name.substring(0, 25) + '...';
        label.classList.add('has-file');
        label.innerHTML = `<i class="fas fa-check-circle"></i> ${input.files[0].name}`;
    } else {
        text.textContent = "Adjuntar Foto/PDF";
        label.classList.remove('has-file');
        label.innerHTML = '<i class="fas fa-paperclip"></i> <span id="text-file">Adjuntar Foto/PDF</span>';
    }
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

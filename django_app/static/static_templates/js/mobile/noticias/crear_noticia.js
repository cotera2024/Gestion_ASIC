$(document).ready(function() {
    const djangoInput = $('#django_planilla_input');
    const initialVal = djangoInput.val();

    if (initialVal) {
        let name = $(`#selectorPlanillaModal option[value="${initialVal}"]`).text();
        if (!name || name === '-- Seleccionar --') {
            const card = $(`.planilla-touch-card[data-id="${initialVal}"]`);
            if (card.length) {
                name = card.data('nombre');
            }
        }
        if (name && name !== '-- Seleccionar --') {
            mostrarLogPlanilla(name);
        }
    }

    $(document).on('click', '.planilla-touch-card', function() {
        const id = $(this).data('id');
        $('.planilla-touch-card').removeClass('is-selected');
        $(this).addClass('is-selected');
        $('#selectorPlanillaModal').val(id);
        $('#btnConfirmarPlanilla').prop('disabled', false);
    });

    $(document).on('input', '#buscarPlanillaInput', function() {
        const query = ($(this).val() || '').toLowerCase().trim();
        let matches = 0;
        $('.planilla-touch-card').each(function() {
            const nombre = ($(this).data('nombre') || '').toString().toLowerCase();
            if (!query || nombre.includes(query)) {
                $(this).show();
                matches++;
            } else {
                $(this).hide();
            }
        });

        $('#noPlanillasFound').remove();
        if (matches === 0 && query) {
            $('#planillasTouchList').append(
                '<div id="noPlanillasFound" class="text-center py-4 text-muted" style="font-size:0.85rem;">' +
                '<i class="fas fa-search me-1"></i> No se encontraron planillas con ese nombre</div>'
            );
        }
    });

    $(document).on('click', '#modalSeleccionPlanilla', function(e) {
        if ($(e.target).closest('.bottom-sheet-style').length === 0) {
            cerrarModalPlanillas();
        }
    });

    $('a.nav-link, .sidebar a, .btn-tech-outline, .btn-link').on('click', function(e){
        const url = $(this).attr('href');
        if(!url || url === '#' || $(this).attr('target') === '_blank') return true;
        e.preventDefault();
        $('.tech-card').css('transform', 'scale(0.99)').css('opacity', '0.7');
        setTimeout(() => { $('main').fadeOut(150, function() { window.location.href = url; }); }, 100);
    });
});

window.abrirModalPlanillas = function() {
    const currentVal = $('#django_planilla_input').val();
    $('#selectorPlanillaModal').val(currentVal);

    $('.planilla-touch-card').removeClass('is-selected');
    if (currentVal) {
        const card = $(`.planilla-touch-card[data-id="${currentVal}"]`);
        if (card.length) {
            card.addClass('is-selected');
            $('#btnConfirmarPlanilla').prop('disabled', false);
        } else {
            $('#btnConfirmarPlanilla').prop('disabled', true);
        }
    } else {
        $('#btnConfirmarPlanilla').prop('disabled', true);
    }

    $('#buscarPlanillaInput').val('');
    $('.planilla-touch-card').show();
    $('#noPlanillasFound').remove();

    $('body').addClass('modal-open');
    $('#modalSeleccionPlanilla').css('display', 'flex').hide().fadeIn(180);
};

window.cerrarModalPlanillas = function() {
    $('#modalSeleccionPlanilla').fadeOut(180, function() {
        $('body').removeClass('modal-open');
    });
};

window.guardarSeleccionPlanilla = function() {
    const selectedId = $('#selectorPlanillaModal').val();
    if (!selectedId) {
        return;
    }

    const selectedCard = $(`.planilla-touch-card[data-id="${selectedId}"]`);
    let selectedName = selectedCard.length ? selectedCard.data('nombre') : $('#selectorPlanillaModal option:selected').text();

    if (!selectedName || selectedName === '-- Seleccionar --') {
        selectedName = 'Planilla #' + selectedId;
    }

    $('#django_planilla_input').val(selectedId);
    mostrarLogPlanilla(selectedName);
    cerrarModalPlanillas();
};

window.quitarPlanilla = function() {
    $('#django_planilla_input').val('');
    $('#selectorPlanillaModal').val('');
    $('.planilla-touch-card').removeClass('is-selected');
    $('#btnConfirmarPlanilla').prop('disabled', true);
    $('#planilla-log').addClass('d-none');
    checkVisibilityContainer();
};

function mostrarLogPlanilla(nombre) {
    $('#planilla-name-display').text(nombre);
    $('#planilla-log').removeClass('d-none').addClass('animate__animated animate__fadeInRight');
    $('#file-preview-container').removeClass('d-none');
}

window.updateFileLog = function(type) {
    if (type === 'img') {
        const input = document.getElementById('custom_input_imagenes');
        const log = document.getElementById('img-log');
        const count = document.getElementById('img-count');

        if (input.files && input.files.length > 0) {
            log.classList.remove('d-none');
            log.classList.add('animate__animated', 'animate__fadeInRight');
            count.textContent = input.files.length + (input.files.length === 1 ? ' Archivo' : ' Archivos');
        } else {
            log.classList.add('d-none');
        }
    }

    if (type === 'doc') {
        const input = document.getElementById('custom_input_archivos');
        const log = document.getElementById('doc-log');
        const count = document.getElementById('doc-count');

        if (input.files && input.files.length > 0) {
            log.classList.remove('d-none');
            log.classList.add('animate__animated', 'animate__fadeInRight');
            count.textContent = input.files.length + (input.files.length === 1 ? ' Archivo' : ' Archivos');
        } else {
            log.classList.add('d-none');
        }
    }

    checkVisibilityContainer();
};

function checkVisibilityContainer() {
    const imgInput = document.getElementById('custom_input_imagenes');
    const docInput = document.getElementById('custom_input_archivos');
    const hasPlanilla = $('#django_planilla_input').val() !== '';

    const hasImg = imgInput.files && imgInput.files.length > 0;
    const hasDoc = docInput.files && docInput.files.length > 0;

    if (hasImg || hasDoc || hasPlanilla) {
        document.getElementById('file-preview-container').classList.remove('d-none');
    } else {
        document.getElementById('file-preview-container').classList.add('d-none');
    }
}

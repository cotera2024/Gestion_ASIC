$(document).ready(function() {

    const djangoInput = $('#django_planilla_input');
    const initialVal = djangoInput.val();

    if (initialVal) {

        const name = $(`#selectorPlanillaModal option[value="${initialVal}"]`).text();
        if(name) {
            mostrarLogPlanilla(name);
        }
    }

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
    $('#modalSeleccionPlanilla').css('display', 'flex').hide().fadeIn(200);
};

window.cerrarModalPlanillas = function() {
    $('#modalSeleccionPlanilla').fadeOut(200);
};

window.guardarSeleccionPlanilla = function() {
    const selectedId = $('#selectorPlanillaModal').val();
    const selectedName = $('#selectorPlanillaModal option:selected').text();

    if (!selectedId) {
        alert("Por favor seleccione una planilla válida.");
        return;
    }

    $('#django_planilla_input').val(selectedId);

    mostrarLogPlanilla(selectedName);

    cerrarModalPlanillas();
};

window.quitarPlanilla = function() {

    $('#django_planilla_input').val('');

    $('#selectorPlanillaModal').val('');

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

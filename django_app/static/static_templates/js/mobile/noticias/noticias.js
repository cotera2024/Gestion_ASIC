var planillaIdActual = null;
var estructuraActual = [];

function cerrarModal(id) {
    $(id).fadeOut(200);
    $('body').css('overflow', 'auto');
}

function abrirModal(id) {
    $(id).css('display', 'flex').hide().fadeIn(200);
    $('body').css('overflow', 'hidden');
}

$(document).ready(function() {

    if($.fn.tooltip) {
        $('[data-toggle="tooltip"]').tooltip();
    }

    $(document).on('click', '.btn-trigger-galeria', function() {
        const imagesData = $(this).data('images');
        const container = $('#carousel-inner-container');
        container.empty();

        if (!imagesData || imagesData.length === 0) return;

        imagesData.forEach((img, index) => {
            const activeClass = index === 0 ? 'active' : '';

            const slideHtml = `
                <div class="carousel-item ${activeClass}">
                    <div class="d-flex align-items-center justify-content-center h-100">
                        <img src="${img.url}" alt="Imagen">
                    </div>
                    <div class="carousel-caption-custom">
                        <a href="${img.url}" download class="btn btn-primary rounded-pill shadow-sm px-4">
                            <i class="fas fa-download mr-2"></i> Descargar
                        </a>
                    </div>
                </div>
            `;
            container.append(slideHtml);
        });

        $('#galleryCounter').text(`Foto 1 de ${imagesData.length}`);
        $('#modalGalería').modal('show');
    });

    $('#carruselImagenes').on('slid.bs.carousel', function() {
        const activeIndex = $('#carousel-inner-container .carousel-item.active').index() + 1;
        const total = $('#carousel-inner-container .carousel-item').length;
        if (total > 0 && activeIndex > 0) {
            $('#galleryCounter').text(`Foto ${activeIndex} de ${total}`);
        }
    });

    $(document).on('click', '.btn-fill-form', function() {
        const btn = $(this);
        const id = btn.data('id');
        planillaIdActual = id;

        try {
            let rawData = $('#form-data-' + id).text();
            estructuraActual = JSON.parse(rawData);
            if (typeof estructuraActual === 'string') {
                estructuraActual = JSON.parse(estructuraActual);
            }
            $('#modalPlanillaTitle').text(btn.data('title') || 'Formulario');
            $('#form-render-wrap').html('<div class="text-center py-4"><div class="spinner-border text-primary" role="status"></div></div>');
            abrirModal('#modalLlenarPlanilla');

            const cargar = (typeof window.cargarLibreria === 'function' && window.FORM_RENDER_URL)
                ? window.cargarLibreria(window.FORM_RENDER_URL)
                : Promise.resolve();

            cargar.then(function() {
                $('#form-render-wrap').empty().append('<form id="rendered-form"></form>');
                const formElement = $('form#rendered-form');
                formElement.formRender({
                    formData: estructuraActual,
                    dataType: 'json',
                    i18n: {
                        locale: 'es-ES',
                        location: window.FORMBUILDER_LANG_PATH || window.FORMBUILDER_URL || '/static/vendor/formbuilder/'
                    }
                });
                iniciarLogicaExcel(formElement, estructuraActual);
            }).catch(function(err) {
                console.error("Error al cargar form-render:", err);
                cerrarModal('#modalLlenarPlanilla');
                alert("No se pudo cargar el formulario.");
            });
        } catch(e) {
            console.error("Error al renderizar formulario:", e);
            alert("Error al cargar el formulario.");
        }
    });

    $('#btnEnviarDatos').click(function() {
        const btn = $(this);
        const form = document.getElementById('rendered-form');

        if($(form).find('.is-invalid:visible').length > 0) {
            alert("Por favor corrige los campos marcados en rojo antes de enviar.");
            return;
        }

        if(!form.checkValidity()) {
            form.reportValidity();
            return;
        }

        btn.prop('disabled', true).text('Enviando...');

        const raw = $(form).serializeArray();
        let datos = {};

        raw.forEach(x => {
            let n = x.name.replace('[]','');
            datos[n] = datos[n] ? [].concat(datos[n], x.value) : x.value;
        });

        const csrfToken = window.CSRF_TOKEN || $('input[name=csrfmiddlewaretoken]').val();

        $.ajax({
            url: '/noticias/' + planillaIdActual + '/',
            type: 'POST',
            data: {
                'action_llenar_planilla': '1',
                'csrfmiddlewaretoken': csrfToken,
                'datos': JSON.stringify(datos),
                ...datos
            },
            success: function(resp) {
                if (resp && resp.status === 'error') {
                    alert(resp.msg || "No se pudieron guardar los datos.");
                    return;
                }
                alert("Guardado exitosamente.");
                cerrarModal('#modalLlenarPlanilla');
            },
            error: function(xhr) {
                let msg = "Error al guardar los datos.";
                if (xhr && xhr.responseJSON && xhr.responseJSON.msg) {
                    msg = xhr.responseJSON.msg;
                }
                alert("" + msg);
            },
            complete: function() {
                btn.prop('disabled', false).text('Enviar Datos');
            }
        });
    });

});

function iniciarLogicaExcel($form, campos) {
    if (window.ASICMotorPlanillas && typeof window.ASICMotorPlanillas.iniciarLogicaExcel === 'function') {
        window.ASICMotorPlanillas.iniciarLogicaExcel($form, campos, {
            esEdicion: false,
            permitirAutocompletadoPersonal: Boolean(window.ASIC_AUTENTICADO),
        });
    }
}

window.verAdjuntos = function(id) {
    const content = $('#adjuntos-ocultos-' + id).html();
    if(!content || !content.trim()) {
        alert("Sin archivos adjuntos.");
        return;
    }
    $('#modalArchivosBody').html(content);
    abrirModal('#modalArchivos');
};

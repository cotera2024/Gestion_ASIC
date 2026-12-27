$(document).ready(function() {

    if ($('#workersTable').length > 0) {
        $('#workersTable').DataTable({
            language: {
                url: '/static/vendor/datatables/i18n/es-ES.json'
            },
            deferRender: true,
            scrollY: '50vh',
            scrollCollapse: true,
            scroller: true,
            responsive: true,
            autoWidth: false
        });
    }

    var inpCedula = $('input[name="cedula_codigo"]');
    var inpNombre = $('input[name="nombre_apellido"]');

    inpCedula.attr('maxlength', '10').on('keypress', function(e) {
        if (e.ctrlKey || e.altKey || e.metaKey || e.key.length > 1) return;
        if (!/^[0-9]$/.test(e.key)) {
            e.preventDefault();
        }
    }).on('input paste', function() {
        var el = $(this);
        setTimeout(function() {
            el.val(el.val().replace(/[^0-9]/g, ''));
        }, 0);
    });

    inpNombre.attr('maxlength', '50').on('keypress', function(e) {
        if (e.ctrlKey || e.altKey || e.metaKey || e.key.length > 1) return;
        if (!/^[A-Za-zÁÉÍÓÚáéíóúÑñ ]$/.test(e.key)) {
            e.preventDefault();
        }
    }).on('input paste', function() {
        var el = $(this);
        setTimeout(function() {
            el.val(el.val().replace(/[^A-Za-zÁÉÍÓÚáéíóúÑñ ]/g, ''));
        }, 0);
    });

    $('form[method="get"]').on('submit', function(e) {
        var ced = $.trim(inpCedula.val() || '');
        var nom = $.trim(inpNombre.val() || '');
        if (!ced && !nom) {
            e.preventDefault();
            if (window.showToast) {
                window.showToast('warning', 'Campo Requerido', 'Debe ingresar una cédula válida para realizar la consulta.', 3000);
            } else if (typeof Swal !== 'undefined') {
                Swal.fire({
                    toast: true,
                    position: 'top-end',
                    icon: 'warning',
                    title: 'Campo Requerido',
                    text: 'Debe ingresar una cédula válida para realizar la consulta.',
                    timer: 3000,
                    timerProgressBar: true,
                    showConfirmButton: false
                });
            } else {
                alert('Debe ingresar una cédula válida para realizar la consulta.');
            }
            inpCedula.focus();
            return false;
        }
    });

    $('a.nav-link, .sidebar a, .btn').not('.btn-generate-pdf').on('click', function(e){
        const url = $(this).attr('href');
        if(!url || url === '#' || $(this).attr('target') === '_blank' || url.startsWith('javascript:') ||
           $(this).attr('download') || /(exportar|descargar|generar|pdf|excel)/i.test(url)) return true;

        e.preventDefault();
        $('main, body').fadeOut(200, function() {
            window.location.href = url;
        });
    });

    $(document).on('click', '.btn-generate-pdf', function(e) {
        e.preventDefault();

        const btn = $(this);
        const url = btn.attr('href');
        if (!url) return;
        if (window.ASICNativo) {
            window.location.href = url;
            return;
        }
        const overlay = $('#reactorOverlay');

        overlay.addClass('active');

        fetch(url)
        .then(response => {
            if (!response.ok) {
                throw new Error("Error en el servidor al generar PDF");
            }
            return response.blob();
        })
        .then(blob => {
            overlay.removeClass('active');
            const fileURL = window.URL.createObjectURL(blob);

            const a = document.createElement('a');
            a.style.display = 'none';
            a.href = fileURL;
            a.download = 'Constancia_ASIC.pdf';
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);

            setTimeout(() => window.URL.revokeObjectURL(fileURL), 10000);
        })
        .catch(error => {
            console.error("Error generando PDF:", error);
            overlay.removeClass('active');

            if (window.showToast) {
                window.showToast('error', 'Error al generar constancia', 'Hubo un error al generar la constancia. Intente de nuevo.', 3500);
            } else if (typeof Swal !== 'undefined') {
                Swal.fire({
                    toast: true,
                    position: 'top-end',
                    icon: 'error',
                    title: 'Error al generar constancia',
                    text: 'Hubo un error al generar la constancia. Intente de nuevo.',
                    timer: 3500,
                    timerProgressBar: true,
                    showConfirmButton: false
                });
            } else {
                alert("Hubo un error al generar la constancia. Intente de nuevo.");
            }
        });
    });
});

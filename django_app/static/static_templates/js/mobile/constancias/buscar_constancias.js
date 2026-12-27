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

$(function () {

    var LOTE = 20;
    var $ocultos = $('.lazy-item.d-none');

    function mostrarLote() {
        $ocultos.slice(0, LOTE).removeClass('d-none');
        $ocultos = $ocultos.slice(LOTE);
    }
    mostrarLote();

    var marcador = document.getElementById('scroll-sentinel');
    if (marcador && 'IntersectionObserver' in window) {
        new IntersectionObserver(function (entradas) {
            if (entradas[0].isIntersecting && $ocultos.length) mostrarLote();
        }).observe(marcador);
    } else {
        while ($ocultos.length) mostrarLote();
    }

    $(document).on('click', '.js-generar-pdf', function (e) {
        e.preventDefault();
        var $enlace = $(this);
        var url = $enlace.attr('href');
        if (!url) return;
        if (window.ASICNativo) {
            window.location.href = url;
            return;
        }
        var $capa = $('#loading-overlay');
        $('#loading-text').text($enlace.data('loading') || 'Generando...');
        $capa.removeClass('d-none');
        fetch(url, { credentials: 'same-origin' })
            .then(function (r) {
                if (!r.ok) throw new Error('estado ' + r.status);
                return r.blob();
            })
            .then(function (archivo) {
                var url = URL.createObjectURL(archivo);
                var a = document.createElement('a');
                a.href = url;
                a.download = $enlace.data('filename') || 'Constancia.pdf';
                document.body.appendChild(a);
                a.click();
                a.remove();
                setTimeout(function () { URL.revokeObjectURL(url); }, 10000);
                window.showToast('success', 'Listo', 'El documento se generó correctamente.');
            })
            .catch(function () {
                window.showToast('error', 'No se pudo generar', 'Revise que los datos del plantel estén completos e intente de nuevo.');
            })
            .finally(function () { $capa.addClass('d-none'); });
    });

    $('input[name="cedula_codigo"]').attr({ maxlength: '10', inputmode: 'numeric' }).on('input', function () {
        this.value = this.value.replace(/[^0-9]/g, '');
    });
    $('input[name="nombre_apellido"]').attr('maxlength', '50').on('input', function () {
        this.value = this.value.replace(/[^A-Za-zÁÉÍÓÚáéíóúÑñ ]/g, '');
    });
    $('input[name="q"]').attr('maxlength', '50');

    $('#search-form').on('submit', function (e) {
        var hayTexto = $(this).find('input[type="text"]').toArray().some(function (c) { return c.value.trim(); });
        if (!hayTexto) {
            e.preventDefault();
            window.showToast('warning', 'Campo requerido', 'Debe ingresar una cédula válida para realizar la consulta.');
        }
    });
});

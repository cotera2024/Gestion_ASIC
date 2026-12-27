$(document).ready(function() {
    $('#noticiasTable').DataTable({
        scrollY: '70vh',
        scrollCollapse: true,
        scroller: true,
        deferRender: true,
        pageLength: 25,
        language: {
            url: '/static/vendor/datatables/i18n/es-ES.json'
        },
        order: [[0, 'desc']],
        columnDefs: [
            { orderable: false, targets: [3, 4, 5] }
        ]
    });
});
function previewImage(url) {
    $('#previewImage').show().attr('src', url);
    $('#previewCarousel').hide().empty();
    $('#previewModal').modal('show');
}
function previewGallery(element, noticiaId) {
    var fila = $(element).closest('tr');
    var thumbs = fila.find('.thumb-img');
    if (thumbs.length === 0) return;
    var items = '';
    thumbs.each(function(idx) {
        var active = idx === 0 ? 'active' : '';
        items += '<div class="carousel-item ' + active + '">' +
            '<img src="' + this.src + '" class="d-block w-100" loading="lazy">' +
            '</div>';
    });
    var carouselHtml = '<div id="carouselPreview" class="carousel slide" data-ride="false">' +
        '<div class="carousel-inner">' + items + '</div>' +
        '<a class="carousel-control-prev" href="#carouselPreview" role="button" data-slide="prev" title="Imagen anterior">' +
        '<span class="carousel-control-prev-icon" aria-hidden="true"></span>' +
        '<span class="visually-hidden">Anterior</span>' +
        '</a>' +
        '<a class="carousel-control-next" href="#carouselPreview" role="button" data-slide="next" title="Imagen siguiente">' +
        '<span class="carousel-control-next-icon" aria-hidden="true"></span>' +
        '<span class="visually-hidden">Siguiente</span>' +
        '</a>' +
        '</div>';
    $('#previewImage').hide();
    $('#previewCarousel').show().html(carouselHtml);
    $('#previewModal').modal('show');
}

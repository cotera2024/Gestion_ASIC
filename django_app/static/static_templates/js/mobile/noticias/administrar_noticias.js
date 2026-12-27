$(document).ready(function() {

    $('.carousel').carousel({
        interval: false
    });

    $('a.nav-link, .sidebar a, .btn-create-new, .btn-tech-action').on('click', function(e){
        const url = $(this).attr('href');
        if(!url || url.startsWith('#') || url === '#' || $(this).attr('target') === '_blank') return;

        e.preventDefault();
        $('.feed-container').fadeOut(150, function() {
            window.location.href = url;
        });
    });
});

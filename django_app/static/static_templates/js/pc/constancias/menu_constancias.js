$(document).ready(function() {
    $('a.supreme-card, a.nav-link, .sidebar a').on('click', function(e){
        const url = $(this).attr('href');
        if(!url || url === '#' || $(this).attr('target') === '_blank') return true;

        e.preventDefault();

        $(this).css('transform', 'scale(0.95)');

        setTimeout(() => {
            $('main').fadeOut(200, function() {
                window.location.href = url;
            });
        }, 150);
    });
});

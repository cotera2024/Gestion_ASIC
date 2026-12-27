document.addEventListener("DOMContentLoaded", () => {

    iniciarParticulas(document.getElementById('tsparticles'), 100);

    if (typeof $ !== 'undefined') {
        $('a.nav-link, .sidebar a, .btn, .export-link').on('click', function(e){
            const url = $(this).attr('href');

            if(!url || url === '#' || $(this).attr('target') === '_blank') return true;

            e.preventDefault();

            $('body').fadeOut(200, function() {
                window.location.href = url;
            });
        });
    }
});

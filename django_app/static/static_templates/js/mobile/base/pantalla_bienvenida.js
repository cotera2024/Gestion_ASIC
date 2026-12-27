document.addEventListener('DOMContentLoaded', function() {
    function sonarAdmin() {
        if (!window.ASIC_Audio) return;
        var promesa = window.ASIC_Audio.play('adminmobile');
        if (promesa) {
            promesa.then(function() {
                limpiar();
            }).catch(function(error) {

            });
        }
    }

    function onTouch(e) {
        sonarAdmin();
    }

    function limpiar() {
        document.removeEventListener('click', onTouch);
        document.removeEventListener('touchstart', onTouch);
        if (document.body) {
            document.body.removeEventListener('click', onTouch);
            document.body.removeEventListener('touchstart', onTouch);
        }
    }

    document.addEventListener('click', onTouch);
    document.addEventListener('touchstart', onTouch);
    if (document.body) {
        document.body.addEventListener('click', onTouch);
        document.body.addEventListener('touchstart', onTouch);
    }

    sonarAdmin();
});

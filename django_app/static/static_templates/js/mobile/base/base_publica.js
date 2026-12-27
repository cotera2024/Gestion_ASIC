document.addEventListener('DOMContentLoaded', function () {
    document.body.addEventListener('click', function(e) {
        if (e.target.closest('a') || e.target.closest('button')) {
            if (window.ASIC_Audio) {
                window.ASIC_Audio.play('click').catch(function() {});
            }
        }
    });
});

        const registrarToque = () => {
            sessionStorage.setItem('usuarioActivo', 'true');
        };
        document.addEventListener('click', registrarToque, { once: true });
        document.addEventListener('touchstart', registrarToque, { once: true });

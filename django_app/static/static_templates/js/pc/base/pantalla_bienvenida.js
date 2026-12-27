document.addEventListener('DOMContentLoaded', function() {
    if (window.ASIC_Audio) {
        var promesa = window.ASIC_Audio.play('desktopWelcome');
        if (promesa) {
            promesa.catch(function(error) {
                if (!window.audioUnlocked) {
                    document.addEventListener('click', function() {
                        window.ASIC_Audio.play('desktopWelcome');
                    }, { once: true });
                }
            });
        }
    }
});

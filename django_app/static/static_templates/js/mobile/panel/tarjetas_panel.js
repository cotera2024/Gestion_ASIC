    document.addEventListener('DOMContentLoaded', function() {
        var soundKey = ASIC_DATOS.sonido_panel;
        function sonarDashboard() {
            if (!window.ASIC_Audio) return;
            var p = window.ASIC_Audio.play(soundKey);
            if (p !== undefined) {
                p.then(function() {
                    console.log("ASIC: " + soundKey + " reproducido con éxito.");
                    remover();
                }).catch(function(err) {
                    console.log("ASIC: Autoplay bloqueado. Esperando toque para sonar " + soundKey);
                });
            }
        }
        function onTouch(e) {
            sonarDashboard();
        }
        function remover() {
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
        sonarDashboard();
    });

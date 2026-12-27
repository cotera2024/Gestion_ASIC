        document.addEventListener('DOMContentLoaded', function() {
            function sonarAdminMobile() {
                if (!window.ASIC_Audio) return;
                var p = window.ASIC_Audio.play('adminmobile');
                if (p !== undefined) {
                    p.then(function() {
                        console.log("ASIC: adminmobile reproducido con éxito.");
                        removerListeners();
                    }).catch(function(err) {
                        console.log("ASIC: Autoplay bloqueado en adminclick. Esperando toque...");
                    });
                }
            }

            function onInteraccionAdmin(e) {
                sonarAdminMobile();
            }

            function removerListeners() {
                document.removeEventListener('click', onInteraccionAdmin);
                document.removeEventListener('touchstart', onInteraccionAdmin);
                if (document.body) {
                    document.body.removeEventListener('click', onInteraccionAdmin);
                    document.body.removeEventListener('touchstart', onInteraccionAdmin);
                }
            }

            document.addEventListener('click', onInteraccionAdmin);
            document.addEventListener('touchstart', onInteraccionAdmin);
            if (document.body) {
                document.body.addEventListener('click', onInteraccionAdmin);
                document.body.addEventListener('touchstart', onInteraccionAdmin);
            }

            sonarAdminMobile();
        });

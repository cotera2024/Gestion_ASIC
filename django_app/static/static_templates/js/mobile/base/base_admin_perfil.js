        function toggleCajaPerfil(event, forzarCierre = false) {

            if(event) {
                event.preventDefault();
                event.stopPropagation();
            }

            var caja = document.getElementById('caja-perfil-custom');

            if (forzarCierre) {
                caja.style.display = 'none';
            } else {
                if (caja.style.display === 'none' || caja.style.display === '') {
                    caja.style.display = 'block';
                } else {
                    caja.style.display = 'none';
                }
            }
        }

        function clickAfueraCaja(event) {
            var caja = document.getElementById('caja-perfil-custom');
            var avatar = document.getElementById('btn-perfil-img');
            if (caja && caja.style.display === 'block') {
                if (event.target !== avatar && !caja.contains(event.target)) {
                    caja.style.display = 'none';
                }
            }
        }
        document.addEventListener('click', clickAfueraCaja);
        document.addEventListener('touchend', clickAfueraCaja);

        (function() {
            console.log("%c--- REVISIÓN ASIC MÓVIL ---", "color: #00d2ff; font-weight: bold;");
            if (window.jQuery) console.log("jQuery Móvil listo");
        })();

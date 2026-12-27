        function volverAtras() {
            if (window.history.length > 1 && document.referrer && document.referrer !== window.location.href) {
                window.history.back();
            } else {
                window.location.href = ASIC_DATOS.url_doctorclick;
            }
        }

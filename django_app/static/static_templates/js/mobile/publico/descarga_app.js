document.addEventListener("DOMContentLoaded", function () {
    var botonDescargaMobile = document.querySelector(".btn-descargar-mobile");
    if (botonDescargaMobile && window.ASIC_Audio) {
        botonDescargaMobile.addEventListener("click", function () {
            try {
                window.ASIC_Audio.play("descarga");
            } catch (e) {

            }
        });
    }
});

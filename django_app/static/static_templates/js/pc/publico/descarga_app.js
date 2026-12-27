document.addEventListener("DOMContentLoaded", function () {
    var botonDescarga = document.querySelector(".btn-descargar");
    if (botonDescarga && window.ASIC_Audio) {
        botonDescarga.addEventListener("click", function () {
            try {
                window.ASIC_Audio.play("descarga");
            } catch (e) {

            }
        });
    }
});

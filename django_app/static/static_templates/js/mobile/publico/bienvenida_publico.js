  document.addEventListener('DOMContentLoaded', function() {

    if (window.ASIC_Audio) {
        let playPromise = window.ASIC_Audio.play("publicomobile");

        if (playPromise !== undefined) {
            playPromise.then(() => {
                console.log("ASIC: publicomobile reproducido con éxito.");
            }).catch(error => {
                console.log("ASIC: Autoplay bloqueado por el navegador. Esperando interacción...");

                const playOnInteraction = (e) => {

                    if (e.target.closest('a') || e.target.closest('button')) {
                        return;
                    }

                    window.ASIC_Audio.play("publicomobile").then(() => {

                        document.body.removeEventListener('click', playOnInteraction);
                        document.body.removeEventListener('touchstart', playOnInteraction);
                    }).catch(e => console.warn("Error al intentar sonar:", e));
                };

                document.body.addEventListener('click', playOnInteraction);
                document.body.addEventListener('touchstart', playOnInteraction);
            });
        }
    }
  });

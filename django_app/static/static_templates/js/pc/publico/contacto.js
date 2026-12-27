document.addEventListener('DOMContentLoaded', function() {
    if (window.ASIC_Audio) {
        var promesaAudio = window.ASIC_Audio.play('supportDesktop');
        if (promesaAudio) {
            promesaAudio.catch(function(error) {
                if (!window.audioUnlocked) {
                    document.addEventListener('click', function() {
                        window.ASIC_Audio.play('supportDesktop');
                    }, { once: true });
                }
            });
        }
    }
    const overlay = document.getElementById("intro-overlay");
    if (overlay) {
        setTimeout(() => {
            overlay.classList.add('fade-out');
            setTimeout(() => {
                overlay.remove();
            }, 1000);
        }, 2500);
    }

    const form = document.querySelector('.contact-form');
    if (form) {
        form.addEventListener('submit', function(e) {
            const btn = form.querySelector('button[type="submit"]');
            if (btn && !btn.classList.contains('submitting')) {
                btn.classList.add('submitting');
                btn.innerHTML = '<span>Enviando mensaje...</span> <i class="fas fa-spinner fa-spin ml-2"></i>';
                btn.style.pointerEvents = 'none';
                btn.style.opacity = '0.8';
            }
        });
    }
});

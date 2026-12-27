document.addEventListener('DOMContentLoaded', function() {
    var form = document.querySelector('form');
    if (form) {
        form.addEventListener('submit', function() {
            var btn = document.getElementById('btn-submit');
            if (btn) {
                btn.innerHTML = 'VERIFICANDO... <i class="fas fa-sync fa-spin ml-2"></i>';
                btn.style.opacity = '0.75';
                btn.style.pointerEvents = 'none';
            }
        });
    }

    if (window.ASIC_Audio) {
        window.ASIC_Audio.play('login').catch(function() {
            document.body.addEventListener('click', function() {
                window.ASIC_Audio.play('login');
            }, { once: true });
        });
    }
});

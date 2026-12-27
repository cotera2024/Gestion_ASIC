    document.addEventListener('DOMContentLoaded', function() {

        const form = document.getElementById('recovery-form');
        if(form) {
            form.addEventListener('submit', function() {
                const btn = document.getElementById('btn-submit');
                btn.innerHTML = 'ENVIANDO... <i class="fas fa-sync fa-spin ml-2"></i>';
                btn.style.opacity = '0.8';
                btn.style.pointerEvents = 'none';
            });
        }
    });

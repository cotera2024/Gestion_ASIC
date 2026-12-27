    document.addEventListener('DOMContentLoaded', function() {

        const btn = document.getElementById('btn-login-redirect');
        if(btn) {
            btn.addEventListener('click', function(e) {
                this.innerHTML = 'CONECTANDO... <i class="fas fa-circle-notch fa-spin ml-2"></i>';
                this.style.pointerEvents = 'none';
            });
        }
    });

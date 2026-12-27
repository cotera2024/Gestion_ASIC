    document.addEventListener('DOMContentLoaded', function() {

        const btn = document.getElementById('btn-return');
        if(btn) {
            btn.addEventListener('click', function(e) {
                this.innerHTML = 'REDIRECCIONANDO... <i class="fas fa-circle-notch fa-spin ml-2"></i>';
                this.style.pointerEvents = 'none';
            });
        }
    });

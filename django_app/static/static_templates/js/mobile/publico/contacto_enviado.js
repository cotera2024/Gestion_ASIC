    document.addEventListener('DOMContentLoaded', function() {

        if (navigator.vibrate) {
            navigator.vibrate([100, 50, 100]);
        }

        let timeLeft = 3;
        const countdownElement = document.getElementById('countdown');

        const timer = setInterval(() => {
            timeLeft--;
            countdownElement.textContent = timeLeft;

            if (timeLeft <= 0) {
                clearInterval(timer);
                window.location.href = ASIC_DATOS.url_home;
            }
        }, 1000);
    });

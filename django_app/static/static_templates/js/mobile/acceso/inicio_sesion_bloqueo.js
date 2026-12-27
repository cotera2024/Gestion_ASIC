            document.addEventListener("DOMContentLoaded", function() {
                var totalSeconds = parseInt(ASIC_DATOS.bloqueo_segundos, 10);
                if (isNaN(totalSeconds) || totalSeconds <= 0) {
                    var mins = parseInt(ASIC_DATOS.bloqueo_minutos, 10);
                    totalSeconds = (isNaN(mins) || mins <= 0 ? 15 : mins) * 60;
                }
                var initialSeconds = Math.max(totalSeconds, 900);
                var display = document.getElementById('lockoutCountdownMobile');
                var progressBar = document.getElementById('lockoutProgressBarMobile');

                function updateTimer() {
                    var m = Math.floor(totalSeconds / 60);
                    var s = totalSeconds % 60;
                    m = m < 10 ? "0" + m : m;
                    s = s < 10 ? "0" + s : s;
                    if (display) display.textContent = m + ":" + s;

                    if (progressBar) {
                        var pct = Math.max(0, Math.min(100, (totalSeconds / initialSeconds) * 100));
                        progressBar.style.width = pct + "%";
                    }

                    if (totalSeconds > 0) {
                        totalSeconds--;
                    } else {
                        if (display) display.textContent = "00:00";
                        setTimeout(function() {
                            window.location.reload();
                        }, 800);
                    }
                }

                updateTimer();
                setInterval(updateTimer, 1000);
            });

(function() {

    if (window.ASIC_MONITOR_ID) {
        clearInterval(window.ASIC_MONITOR_ID);
        window.ASIC_MONITOR_ID = null;
    }

    const CONFIG = {
        intervalo: 5000,
        url: window.SYSTEM_STATS_URL,
        anillos: ['ring-cpu', 'ring-ram', 'ring-disk']
    };

    function actualizarInterfaz(data) {
        CONFIG.anillos.forEach(id => {
            const el = document.getElementById(id);
            if (el) {

                const val = parseFloat(data[id.replace('ring-', '')]) || 0;
                el.style.strokeDashoffset = 100 - Math.min(Math.max(val, 0), 100);

                if (window.jQuery) {
                    let texto;
                    if (id === 'ring-ram') {
                        texto = `RAM: ${data.ram}% (${data.ram_mb} MB)`;
                    } else if (id === 'ring-disk') {
                        texto = data.disk_text || `DISCO: ${val}% (${data.disk_total || '0 MB'})`;
                    } else {
                        texto = `CPU: ${val}%`;
                    }

                    const $parent = window.jQuery(el).closest('.metric-item');
                    $parent.attr('data-original-title', texto);
                    if ($parent.is(':hover')) $parent.tooltip('hide').tooltip('show');
                }
            }
        });
    }

    async function tick() {

        if (!document.getElementById('ring-cpu')) {
            console.log("ASIC: Vista cambiada. Deteniendo monitor.");
            detener();
            return;
        }

        try {
            const response = await fetch(`${CONFIG.url}?_t=${Date.now()}`);
            if (response.ok) {
                const data = await response.json();
                actualizarInterfaz(data);
            }
        } catch (e) {
            console.warn("ASIC: Error de red en métricas.");
        }
    }

    function iniciar() {
        detener();

        if (window.jQuery) {
            window.jQuery('[data-toggle="tooltip"]').tooltip({ html: true });
        }

        tick();
        window.ASIC_MONITOR_ID = setInterval(tick, CONFIG.intervalo);
        console.log("ASIC: Monitor de sistema reactivado.");
    }

    function detener() {
        if (window.ASIC_MONITOR_ID) {
            clearInterval(window.ASIC_MONITOR_ID);
            window.ASIC_MONITOR_ID = null;
        }
    }

    window.addEventListener('pageshow', (e) => { iniciar(); });
    window.addEventListener('pagehide', detener);
    document.addEventListener('visibilitychange', () => {
        document.hidden ? detener() : iniciar();
    });

    if (document.readyState === 'complete') iniciar();

})();

if (window.jQuery) {
    window.jQuery(document).ready(function($) {

        $('#warningModal, #configDriveModal').on('show.bs.modal', function () {
            if (window.ASIC_Audio) {
                window.ASIC_Audio.play('warning').catch(function(err) {});
            }
        });
    });
}

document.getElementById('btnRunNowMobile').addEventListener('click', async function() {
    const btn = this;
    const ok = await window.asicConfirm('¿Desea ejecutar un respaldo inmediato en segundo plano?', {
        titulo: 'Iniciar Respaldo',
        textoConfirmar: 'Iniciar ahora',
        peligro: false,
        icono: 'fas fa-shield-alt'
    });
    if (!ok) return;
    btn.disabled = true;
    fetch(ASIC_DATOS.url_ejecutar_respaldo_ahora, {
        method: 'POST',
        headers: { 'X-CSRFToken': CSRF_TOKEN }
    })
    .then(r => r.json())
    .then(d => {
        alert(d.message);
        setTimeout(() => location.reload(), 3000);
    });
});
async function eliminarRespaldoMobile(filename, cardId) {
    const ok = await window.asicConfirm('¿Está seguro de eliminar el respaldo:\n' + filename + '?', {
        titulo: 'Eliminar Respaldo',
        textoConfirmar: 'Sí, eliminar'
    });
    if (!ok) return;
    const fd = new FormData();
    fd.append('filename', filename);
    fetch(ASIC_DATOS.url_eliminar_respaldo_auto, {
        method: 'POST',
        headers: { 'X-CSRFToken': CSRF_TOKEN },
        body: fd
    })
    .then(r => r.json())
    .then(d => {
        if(d.status === 'ok') document.getElementById(cardId).remove();
        else alert(d.message);
    });
}
async function restaurarRespaldoMobile(filename) {
    const ok = await window.asicConfirm('Se sobrescribirá la base de datos actual con el respaldo:\n' + filename + '\n\n¿Desea continuar?', {
        titulo: 'Restaurar Respaldo',
        textoConfirmar: 'Sí, restaurar'
    });
    if (!ok) return;

    const $modal = window.jQuery ? window.jQuery('#progressModalMobile') : null;
    const bar = document.getElementById('progressBarFillMobile');
    const msg = document.getElementById('progressMessageMobile');
    if (bar) { bar.style.width = '0%'; bar.textContent = '0%'; }
    if (msg) msg.textContent = 'Iniciando restauración...';
    if ($modal && typeof $modal.modal === 'function') $modal.modal('show');

    const fd = new FormData();
    fd.append('filename', filename);
    fetch(ASIC_DATOS.url_restaurar_respaldo_auto, {
        method: 'POST',
        headers: { 'X-CSRFToken': CSRF_TOKEN },
        body: fd
    })
    .then(r => r.json())
    .then(d => {
        if (d.status !== 'started') {
            if ($modal && typeof $modal.modal === 'function') $modal.modal('hide');
            alert(d.message || 'No se pudo iniciar la restauración.');
            return;
        }
        const intervalo = setInterval(() => {
            fetch(ASIC_DATOS.url_get_progress + '?token=' + encodeURIComponent(PROGRESS_TOKEN) + '&t=' + Date.now())
            .then(res => res.json())
            .then(data => {
                const pct = parseInt(data.percent, 10) || 0;
                if (bar) { bar.style.width = pct + '%'; bar.textContent = pct + '%'; }
                if (msg && data.message) msg.textContent = data.message;
                if (data.status === 'error') {
                    clearInterval(intervalo);
                    if ($modal && typeof $modal.modal === 'function') $modal.modal('hide');
                    alert(data.message || 'Error durante la restauración.');
                } else if (pct >= 100 || data.status === 'finished' || data.status === 'completed' || data.message === 'Listo') {
                    clearInterval(intervalo);
                    if (msg) msg.textContent = 'Restauración completada. Recargando...';
                    setTimeout(() => { location.href = ASIC_DATOS.url_admin_dashboard; }, 2000);
                }
            })
            .catch(() => {});
        }, 1200);
    })
    .catch(() => {
        if ($modal && typeof $modal.modal === 'function') $modal.modal('hide');
        alert('Error de conexión al iniciar la restauración.');
    });
}

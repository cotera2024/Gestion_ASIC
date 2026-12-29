document.getElementById('btnRunNow').addEventListener('click', async function() {
    const btn = this;
    const ok = await window.asicConfirm('¿Desea iniciar un respaldo automático ahora mismo en segundo plano?', {
        titulo: 'Iniciar Respaldo',
        textoConfirmar: 'Iniciar ahora',
        peligro: false,
        icono: 'fas fa-shield-alt'
    });
    if (!ok) return;

    btn.disabled = true;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Iniciando...';

    fetch(ASIC_DATOS.url_ejecutar_respaldo_ahora, {
        method: 'POST',
        headers: {
            'X-CSRFToken': CSRF_TOKEN,
            'Content-Type': 'application/json'
        }
    })
    .then(r => r.json())
    .then(data => {
        alert(data.message);
        setTimeout(() => location.reload(), 3000);
    })
    .catch(e => {
        alert('Error al comunicar con el servidor: ' + e);
        btn.disabled = false;
        btn.innerHTML = '<i class="fas fa-play"></i> Ejecutar Respaldo Ahora';
    });
});

async function eliminarRespaldo(filename, cardId) {
    const ok = await window.asicConfirm(`¿Está seguro de eliminar permanentemente el respaldo:\n${filename}?`, {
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
    .then(data => {
        if(data.status === 'ok') {
            const card = document.getElementById(cardId);
            if(card) {
                card.style.opacity = '0';
                setTimeout(() => card.remove(), 300);
            }
        } else {
            alert('Error: ' + data.message);
        }
    })
    .catch(e => alert('Error en la petición: ' + e));
}

async function confirmarRestauracion(filename) {
    const ok = await window.asicConfirm(`¿Está seguro de restaurar el respaldo:\n${filename}?\n\nEsta acción reemplazará la información actual por la de esta copia de seguridad.`, {
        titulo: 'Restaurar Copia de Seguridad',
        textoConfirmar: 'Sí, restaurar'
    });
    if (!ok) return;

    const modal = new bootstrap.Modal(document.getElementById('progressModal'));
    modal.show();

    const fd = new FormData();
    fd.append('filename', filename);

    fetch(ASIC_DATOS.url_restaurar_respaldo_auto, {
        method: 'POST',
        headers: { 'X-CSRFToken': CSRF_TOKEN },
        body: fd
    })
    .then(r => r.json())
    .then(data => {
        if(data.status === 'started') {
            iniciarMonitoreoProgreso(modal);
        } else {
            alert('Error: ' + data.message);
            modal.hide();
        }
    })
    .catch(e => {
        alert('Error al iniciar restauración: ' + e);
        modal.hide();
    });
}
function iniciarMonitoreoProgreso(modal) {
    const bar = document.getElementById('progressBarFill');
    const msg = document.getElementById('progressMessage');

    const interval = setInterval(() => {
        fetch(ASIC_DATOS.url_get_progress + "?token=" + encodeURIComponent(PROGRESS_TOKEN) + "&t=" + Date.now())
        .then(r => r.json())
        .then(data => {
            const pct = parseInt(data.percent, 10) || 0;
            bar.style.width = pct + '%';
            bar.innerText = pct + '%';
            if (data.message) msg.innerText = data.message;

            if (data.status === 'error') {
                clearInterval(interval);
                if (modal) modal.hide();
                alert(data.message || 'Ocurrió un error durante la restauración.');
            } else if (pct >= 100 || data.status === 'finished' || data.status === 'completed' || data.message === 'Listo') {
                clearInterval(interval);
                msg.innerText = 'Restauración completada con éxito. Recargando...';
                setTimeout(() => {
                    location.href = ASIC_DATOS.url_admin_dashboard;
                }, 2000);
            }
        })
        .catch(() => {});
    }, 1000);
}

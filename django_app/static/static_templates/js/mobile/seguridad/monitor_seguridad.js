document.addEventListener('DOMContentLoaded', function() {

    const btnsDesbloquear = document.querySelectorAll('.btn-desbloquear-mobile');
    btnsDesbloquear.forEach(btn => {
        btn.addEventListener('click', async function() {
            const ip = (this.getAttribute('data-ip') || '').trim();
            const usuario = (this.getAttribute('data-usuario') || '').trim();
            const etiqueta = (this.getAttribute('data-etiqueta') || ip || usuario).trim();
            const ok = await window.asicConfirm(`¿Desbloquear acceso para ${etiqueta}?`, {
                titulo: 'Desbloquear Acceso',
                textoConfirmar: 'Sí, desbloquear',
                peligro: false,
                icono: 'fas fa-unlock-alt'
            });
            if (!ok) return;

            const fd = new FormData();
            if (ip) fd.append('ip', ip);
            if (usuario) fd.append('usuario', usuario);
            fd.append('csrfmiddlewaretoken', ASIC_DATOS.csrf_token);

            fetch(ASIC_DATOS.url_desbloquear_ip_ajax, {
                method: 'POST',
                body: fd,
                headers: {'X-Requested-With': 'XMLHttpRequest'}
            })
            .then(res => res.json())
            .then(data => {
                window.asicAlert(data.message).then(() => {
                    if(data.status === 'ok') window.location.reload();
                });
            })
            .catch(err => {
                window.asicAlert('Error al conectar con el servidor.');
            });
        });
    });

    const btnVaciarMobile = document.getElementById('btnVaciarMobile');
    if (btnVaciarMobile) {
        btnVaciarMobile.addEventListener('click', async function() {
            const opcion = await window.asicConfirm("¿Desea limpiar los registros rutinarios e informativos?\nSe preservarán las alertas críticas de seguridad.", {
                titulo: 'Limpiar Historial',
                textoConfirmar: 'Sí, limpiar'
            });
            if (!opcion) return;

            const fd = new FormData();
            fd.append('modo', 'no_criticos');
            fd.append('csrfmiddlewaretoken', ASIC_DATOS.csrf_token);

            fetch(ASIC_DATOS.url_limpiar_registros_seguridad_ajax, {
                method: 'POST',
                body: fd,
                headers: {'X-Requested-With': 'XMLHttpRequest'}
            })
            .then(res => res.json())
            .then(data => {
                window.asicAlert(data.message).then(() => {
                    if(data.status === 'ok') window.location.reload();
                });
            })
            .catch(err => {
                window.asicAlert('Error al conectar con el servidor.');
            });
        });
    }

});

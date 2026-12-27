document.addEventListener('DOMContentLoaded', function() {

    const btnsDesbloquear = document.querySelectorAll('.btn-desbloquear');
    btnsDesbloquear.forEach(btn => {
        btn.addEventListener('click', async function() {
            const ip = (this.getAttribute('data-ip') || '').trim();
            const usuario = (this.getAttribute('data-usuario') || '').trim();
            const etiqueta = (this.getAttribute('data-etiqueta') || ip || usuario).trim();
            const ok = await window.asicConfirm(`¿Desea desbloquear ${etiqueta}?`, {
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
                if(data.status === 'ok') {
                    window.asicAlert(data.message).then(() => window.location.reload());
                } else {
                    window.asicAlert('Error: ' + data.message);
                }
            })
            .catch(err => {
                window.asicAlert('Error de conexión al intentar desbloquear el equipo.');
            });
        });
    });

    const btnConfirmarLimpieza = document.getElementById('btnConfirmarLimpieza');
    if (btnConfirmarLimpieza) {
        btnConfirmarLimpieza.addEventListener('click', async function() {
            const modo = document.querySelector('input[name="modoLimpieza"]:checked').value;
            const desc = modo === 'todos' ? 'TODO el historial' : 'los movimientos e informativos';
            const ok = await window.asicConfirm(`¿Está completamente seguro de que desea eliminar ${desc}? Esta acción no se puede deshacer.`, {
                titulo: 'Limpiar Historial de Seguridad',
                textoConfirmar: 'Sí, eliminar'
            });
            if (!ok) return;

            btnConfirmarLimpieza.disabled = true;
            btnConfirmarLimpieza.innerHTML = '<i class="fas fa-spinner fa-spin mr-1"></i> Borrando...';

            const fd = new FormData();
            fd.append('modo', modo);
            fd.append('csrfmiddlewaretoken', ASIC_DATOS.csrf_token);

            fetch(ASIC_DATOS.url_limpiar_registros_seguridad_ajax, {
                method: 'POST',
                body: fd,
                headers: {'X-Requested-With': 'XMLHttpRequest'}
            })
            .then(res => res.json())
            .then(data => {
                if(data.status === 'ok') {
                    window.asicAlert(data.message).then(() => window.location.reload());
                } else {
                    window.asicAlert('Error: ' + data.message);
                    btnConfirmarLimpieza.disabled = false;
                    btnConfirmarLimpieza.innerHTML = '<i class="fas fa-trash-alt mr-1"></i> Confirmar y Borrar';
                }
            })
            .catch(err => {
                window.asicAlert('Error de conexión al intentar limpiar los registros.');
                btnConfirmarLimpieza.disabled = false;
                btnConfirmarLimpieza.innerHTML = '<i class="fas fa-trash-alt mr-1"></i> Confirmar y Borrar';
            });
        });
    }

    const cardNoCriticos = document.getElementById('cardModoNoCriticos');
    const cardTodos = document.getElementById('cardModoTodos');
    const radioNoCriticos = document.getElementById('modoNoCriticos');
    const radioTodos = document.getElementById('modoTodos');

    function actualizarEstiloTarjetasModal() {
        if (!cardNoCriticos || !cardTodos) return;
        if (radioNoCriticos && radioNoCriticos.checked) {
            cardNoCriticos.classList.add('selected-safe');
            cardTodos.classList.remove('selected-danger');
        } else if (radioTodos && radioTodos.checked) {
            cardTodos.classList.add('selected-danger');
            cardNoCriticos.classList.remove('selected-safe');
        }
    }

    if (radioNoCriticos) radioNoCriticos.addEventListener('change', actualizarEstiloTarjetasModal);
    if (radioTodos) radioTodos.addEventListener('change', actualizarEstiloTarjetasModal);

});

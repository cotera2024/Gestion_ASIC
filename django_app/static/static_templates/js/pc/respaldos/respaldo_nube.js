    window.LOGOUT_URL = window.BACKUP_URLS.logout;

var onConfirmCallback = null;
var pollingInterval = null;
var currentAction = "";
var lastFileId = "";
var lastFileName = "";
var lastLogMsg = "";
var isBackupSuccess = false;

const MSG_MAP = {
    "Iniciando": "Iniciando...",
    "Conectando": "Conectando con Google Drive...",
    "Consultando manifiesto de seguridad": "Comprobando el respaldo...",
    "Exportando": "Respaldando la base de datos...",
    "Protegiendo el respaldo": "Protegiendo el respaldo...",
    "Firmando": "Comprobando el respaldo...",
    "Empaquetando respaldo": "Empaquetando el respaldo...",
    "Comprimiendo": "Empaquetando archivos...",
    "Subiendo a Drive": "Subiendo a Google Drive...",
    "Descargando": "Descargando desde Google Drive...",
    "Desencriptando": "Abriendo el respaldo...",
    "Validando integridad": "Comprobando que el respaldo esté completo...",
    "Reseteando": "Preparando la base de datos...",
    "Importando": "Restaurando los datos...",
    "Actualizando Media": "Restaurando expedientes y archivos...",
    "Restaurando": "Restaurando archivos...",
    "Purgando": "Limpiando archivos temporales...",
    "Finalizado": "Operación completada.",
    "Listo": "Finalizado."
};

function translate(raw) {
    if (!raw) return "...";
    const key = Object.keys(MSG_MAP).find(k => raw.includes(k));
    return key ? MSG_MAP[key] : raw;
}

function truncateFilename(filename, maxLen = 35) {
    if (filename.length <= maxLen) return filename;
    const ext = filename.split('.').pop();
    const name = filename.slice(0, maxLen - ext.length - 4) + "..." + ext;
    return name;
}

function addLog(target, text, isError = false) {
    const feed = $(target === 'backup' ? '#log-feed-cloud-backup' : '#log-feed-cloud-restore');
    if (!feed.length) return;
    const now = new Date().toTimeString().split(' ')[0];
    const color = isError ? '#ff4d6d' : '#aaddff';
    const item = $('<div>', { class: 'log-item' });
    $('<span>', { class: 'log-time', text: '[' + now + '] ' }).appendTo(item);
    $('<span>', { class: 'log-msg', css: { color: color }, text: String(text || '') }).appendTo(item);
    feed.prepend(item);
}

$(document).ready(function() {
    console.log("Respaldo en la nube listo.");

    let qUsed = window.DRIVE_QUOTA ? window.DRIVE_QUOTA.used : 0;
    let qTot = window.DRIVE_QUOTA ? window.DRIVE_QUOTA.total : 1;
    if (qTot <= 0) qTot = 1;
    let pct = Math.round((qUsed / qTot) * 100);
    if (pct > 100) pct = 100;
    if (isNaN(pct)) pct = 0;

    let bar = $('#quotaBar');
    bar.css('width', pct + '%').attr('aria-valuenow', pct).text('');
    let label = $('#quotaBarLabel');
    if (!label.length) {
        bar.parent().addClass('position-relative');
        label = $('<span>', { id: 'quotaBarLabel', class: 'quota-progress-label' }).appendTo(bar.parent());
    }
    label.text(pct + '% Usado');

    if (pct > 85) {
        bar.css('background', 'linear-gradient(90deg, #dc2626, #ef4444)');
    } else if (pct > 60) {
        bar.css('background', 'linear-gradient(90deg, #d97706, #f59e0b)');
    } else {
        bar.css('background', 'linear-gradient(90deg, #2563eb, #00d8ff)');
    }

    const formatBytes = (bytes) => {
        if (!bytes || bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    };

    $('#qUsedText').text(formatBytes(qUsed));
    $('#qTotalText').text(formatBytes(qTot));

    $('#btnConfirmAction').on('click', function() {
        $('#universalConfirmModal').modal('hide');
        if (typeof onConfirmCallback === 'function') {
            onConfirmCallback();
        }
    });

    $('#inputPwdBackup').on('input', function() {
        const btn = $('#btnConfirmarBackup');
        if ($(this).val().length > 0) {
            btn.html('<i class="fa fa-lock mr-1"></i> Continuar con clave');
        } else {
            btn.html('<i class="fa fa-rocket mr-1"></i> Continuar sin clave');
        }
    });

    $('#inputPwdRestore').on('input', function() {
        const btn = $('#btnConfirmarRestoreHibrido');
        if ($(this).val().length > 0) {
            btn.html('<i class="fa fa-key mr-1"></i> Desbloquear y Restaurar');
        } else {
            btn.html('<i class="fa fa-undo mr-1"></i> Autorizar Restauración');
        }
    });
});

function verificarConfiguracionOModal() {
    if (!window.DRIVE_CONFIGURADA) {
        const msgEl = $('#modalDriveIncompletoMsg');
        if (window.DRIVE_MOTIVO === 'falta_json') {
            msgEl.html('No se ha detectado el <strong>archivo JSON de configuración</strong>. Debes cargarlo en los ajustes del sistema para habilitar la nube.');
        } else if (window.DRIVE_MOTIVO === 'falta_auth') {
            msgEl.html('El archivo JSON está cargado, pero la cuenta de Google Drive <strong>aún no ha sido autorizada</strong>. Debes autorizar el acceso en los ajustes.');
        } else {
            msgEl.html('Para usar respaldos en la nube, debes cargar el <strong>archivo JSON de configuración</strong> de Google Drive y autorizar la conexión.');
        }
        $('#modalDriveIncompleto').modal('show');
        return false;
    }
    return true;
}

function preguntar(titulo, mensaje, subtexto, tipo, callback) {
    $('#uniConfirmTitle').html('<i class="fa fa-question-circle mr-2"></i>' + titulo);
    $('#uniConfirmMsg').text(mensaje);
    $('#uniConfirmSub').html(subtexto);

    var btn = $('#btnConfirmAction');
    btn.removeClass('btn-primary btn-danger btn-success btn-warning');

    if (tipo === 'danger') btn.addClass('btn-danger');
    else if (tipo === 'success') btn.addClass('btn-success');
    else btn.addClass('btn-primary');

    onConfirmCallback = callback;
    $('#universalConfirmModal').modal('show');
}

function notificar(titulo, mensaje, tipo) {
    window.showToast(tipo, titulo, mensaje);
}

function prepararBorrado(fileId) {
    preguntar("Eliminar Respaldo", "¿Borrar permanentemente este archivo de Google Drive?", "Esta acción es irreversible.", "danger", function() {
        ejecutarBorrado(fileId);
    });
}

function ejecutarBorrado(fileId) {
    const formData = new FormData();
    formData.append('file_id', fileId);
    formData.append('csrfmiddlewaretoken', window.BACKUP_URLS.csrf);

    fetch(window.BACKUP_URLS.borrar, {
        method: 'POST', body: formData, headers: {'X-Requested-With': 'XMLHttpRequest'}
    })
    .then(r => r.json())
    .then(data => {
        if (data.status === 'deleted') {
            $('#row-' + fileId).fadeOut(400, function(){ $(this).remove(); });
            notificar("Eliminado", "Archivo eliminado exitosamente de Google Drive.", "success");
        } else {
            notificar("Error", data.error || "No se pudo eliminar el archivo.", "error");
        }
    })
    .catch(err => notificar("Error", err.message || "Error al conectar.", "error"));
}

function prepararBackup() {
    if (!verificarConfiguracionOModal()) return;
    $('#inputPwdBackup').val('');
    $('#modalPasswordBackup').modal('show');
}

function procesarBackupConClave() {
    let pwd = $('#inputPwdBackup').val();
    if (pwd.length > 0 && pwd.length < 8) {
        notificar("Contraseña Débil", "La contraseña personalizada debe contener al menos 8 caracteres.", "error");
        return;
    }
    $('#modalPasswordBackup').modal('hide');
    preguntar("Iniciar Respaldo en la Nube", "¿Crear un respaldo y subirlo a Google Drive?", "Se comprobará la conexión y el espacio disponible.", "success", function() {
        iniciarProcesoAjax('backup', null, pwd);
    });
}

function prepararRestauracion(fileId, titulo) {
    if (!verificarConfiguracionOModal()) return;
    lastFileId = fileId;
    lastFileName = titulo;

    if (titulo.includes('HYBRID')) {
        mostrarModalClaveHibrida(fileId, titulo);
    } else {
        preguntar("Restaurar Sistema", "Restaurar: " + titulo, "<strong class='text-danger'>Sobrescribirá de forma atómica la base de datos actual.</strong>", "danger", function() {
            iniciarProcesoAjax('restore', fileId, "");
        });
    }
}

function mostrarModalClaveHibrida(fileId, titulo) {
    $('#hiddenFileIdRestore').val(fileId);
    $('#hiddenFileNameRestore').val(titulo);
    $('#lblFileNameRestore').text(titulo);
    $('#inputPwdRestore').val('');
    $('#modalPasswordRestore').modal('show');
}

function procesarRestoreConClave() {
    let pwd = $('#inputPwdRestore').val();
    if (pwd.trim() === "") {
        notificar("Error", "Debes ingresar la contraseña de este respaldo.", "error");
        return;
    }
    $('#modalPasswordRestore').modal('hide');
    let fileId = $('#hiddenFileIdRestore').val();
    preguntar("Confirmar Sobrescritura", "Estás a punto de reescribir la base de datos", "<strong class='text-danger'>Esta acción reemplazará los datos actuales por los del respaldo.</strong>", "danger", function() {
        iniciarProcesoAjax('restore', fileId, pwd);
    });
}

function iniciarProcesoAjax(tipo, fileId=null, password="") {
    currentAction = tipo;
    let url = "";
    let formData = new FormData();
    formData.append('csrfmiddlewaretoken', window.BACKUP_URLS.csrf);

    if (password.trim() !== "") {
        formData.append('password', password);
    }

    if (tipo === 'backup') {
        url = window.BACKUP_URLS.backup;
        formData.append('backup_token', $('input[name="backup_token"]').val());

        $('#cloudBackupNormal').slideUp(250, function() {
            $('#cloudBackupProgress').slideDown(250);
        });

        $('#spinning-core-cloud-backup').show();
        $('#success-icon-cloud-backup').hide();
        $('#title-progress-cloud-backup').text("Creando y subiendo el respaldo...");
        $('#status-text-cloud-backup').text("INICIANDO...").removeClass('badge-success badge-danger').addClass('badge-primary');
        $('#p-bar-cloud-backup').css('width', '0%').text('0%').removeClass('bg-danger bg-success');
        $('#log-feed-cloud-backup').empty();
        $('#boxVolverCloudBackup').hide();
        isBackupSuccess = false;

        addLog('backup', 'Iniciando proceso de respaldo cifrado...');
        addLog('backup', 'Verificando conectividad con Google Drive...');
    } else {
        url = window.BACKUP_URLS.restore;
        formData.append('file_id', fileId);

        $('#cloudRestoreNormal').slideUp(250, function() {
            $('#cloudRestoreProgress').slideDown(250);
        });

        $('#spinning-core-cloud-restore').show();
        $('#success-icon-cloud-restore').hide();
        $('#title-progress-cloud-restore').text("Descargando y Restaurando desde Drive...");
        $('#status-text-cloud-restore').text("PREPARANDO...").removeClass('badge-success badge-danger').addClass('badge-danger');
        $('#p-bar-cloud-restore').css('width', '0%').text('0%').removeClass('bg-danger bg-success');
        $('#log-feed-cloud-restore').empty();
        $('#boxVolverCloudRestore').hide();

        addLog('restore', 'Iniciando descarga segura desde Google Drive...');
    }

    fetch(url, {
        method: 'POST', body: formData, headers: {'X-Requested-With': 'XMLHttpRequest'}
    })
    .then(r => r.json())
    .then(data => {
        if (data.error) throw new Error(data.error);
        if (data.task_id) iniciarPolling(data.task_id);
    })
    .catch(err => mostrarErrorInCard(err.message));
}

function iniciarPolling(taskId) {
    if (pollingInterval) clearInterval(pollingInterval);
    const statusUrlBase = window.BACKUP_URLS.poll.replace('00000', taskId);

    pollingInterval = setInterval(() => {
        const urlConBuster = statusUrlBase + "?nocache=" + new Date().getTime();
        fetch(urlConBuster)
        .then(res => res.json())
        .then(data => actualizarUIInCard(data))
        .catch(err => console.warn("Polling espera...", err));
    }, 1500);
}

function actualizarUIInCard(data) {
    const isBackup = (currentAction === 'backup');
    const bar = isBackup ? $('#p-bar-cloud-backup') : $('#p-bar-cloud-restore');
    const statusText = isBackup ? $('#status-text-cloud-backup') : $('#status-text-cloud-restore');
    const targetFeed = isBackup ? 'backup' : 'restore';

    if (data && data.percent !== undefined) {
        let pct = parseInt(data.percent);
        bar.css('width', pct + "%").text(pct + "%");

        let rawMsg = data.message || "";
        let displayMsg = translate(rawMsg);

        if (rawMsg !== lastLogMsg && rawMsg !== "") {
            lastLogMsg = rawMsg;
            addLog(targetFeed, displayMsg);
        }

        if (pct < 30) {
            statusText.text("EMPAQUETANDO...");
        } else if (pct < 70) {
            statusText.text(isBackup ? "PROTEGIENDO EL RESPALDO..." : "ABRIENDO EL RESPALDO...");
        } else if (pct < 95) {
            statusText.text(isBackup ? "SUBIENDO A DRIVE..." : "COMPROBANDO EL RESPALDO...");
        } else {
            statusText.text("FINALIZANDO...");
        }
    }

    if (data && data.status === 'finished') {
        clearInterval(pollingInterval);
        bar.css('width', '100%').text('100%').addClass('bg-success');

        if (isBackup) {
            isBackupSuccess = true;
            $('#spinning-core-cloud-backup').hide();
            $('#success-icon-cloud-backup').fadeIn(300);
            $('#title-progress-cloud-backup').text("¡Respaldo Completado Exitosamente!");
            statusText.text("COMPLETADO").removeClass('badge-primary badge-danger').addClass('badge-success');
            addLog('backup', 'Respaldo sincronizado en Google Drive con éxito.');
            $('#boxVolverCloudBackup').fadeIn(300);
        } else {
            $('#spinning-core-cloud-restore').hide();
            $('#success-icon-cloud-restore').fadeIn(300);
            $('#title-progress-cloud-restore').text("¡Sistema Restaurado Exitosamente!");
            statusText.text("COMPLETADO").removeClass('badge-danger').addClass('badge-success');
            addLog('restore', 'Base de datos restaurada. Procediendo al reinicio de seguridad...');

            setTimeout(() => {
                $('#reinicioModal').modal('show');
                setTimeout(() => $("#barraReinicio").css('width', '0%'), 100);

                let s = 3;
                const intervalo = setInterval(() => {
                    s--;
                    $("#cuentaRegresiva").text(s);
                    if (s <= 0) {
                        clearInterval(intervalo);
                        window.location.href = window.LOGOUT_URL;
                    }
                }, 1000);
            }, 1800);
        }
    }

    if (data && data.status === 'error') {
        mostrarErrorInCard(data.error || "Error no especificado durante la operación.");
    }
}

function mostrarErrorInCard(msg) {
    clearInterval(pollingInterval);
    const isBackup = (currentAction === 'backup');
    const bar = isBackup ? $('#p-bar-cloud-backup') : $('#p-bar-cloud-restore');
    const statusText = isBackup ? $('#status-text-cloud-backup') : $('#status-text-cloud-restore');
    const boxVolver = isBackup ? $('#boxVolverCloudBackup') : $('#boxVolverCloudRestore');
    const core = isBackup ? $('#spinning-core-cloud-backup') : $('#spinning-core-cloud-restore');
    const title = isBackup ? $('#title-progress-cloud-backup') : $('#title-progress-cloud-restore');
    const targetFeed = isBackup ? 'backup' : 'restore';

    core.hide();
    bar.addClass('bg-danger');
    statusText.text("ERROR").removeClass('badge-primary badge-success').addClass('badge-danger');
    title.text("Operación Detenida");

    addLog(targetFeed, "Error: " + msg, true);
    boxVolver.fadeIn(300);

    if (msg.includes('DETECTADO') || msg.includes('requiere contraseña')) {
        notificar("Contraseña Requerida", msg, "error");
    }
}

function restablecerCardCloudBackup() {
    if (isBackupSuccess) {

        window.location.href = window.location.pathname + "?r=" + new Date().getTime();
    } else {
        $('#cloudBackupProgress').slideUp(250, function() {
            $('#cloudBackupNormal').slideDown(250);
        });
    }
}

function restablecerCardCloudRestore() {
    $('#cloudRestoreProgress').slideUp(250, function() {
        $('#cloudRestoreNormal').slideDown(250);
    });
};

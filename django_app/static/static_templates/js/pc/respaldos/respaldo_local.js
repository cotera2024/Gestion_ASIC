    window.USER_ID = JSON.parse(document.getElementById("user-id-data").textContent);
    const _tokenEl = document.getElementById("progress-token-data");
    window.PROGRESS_TOKEN = _tokenEl ? JSON.parse(_tokenEl.textContent) : "";

document.addEventListener("DOMContentLoaded", () => {

    const POLL_URL = window.BACKUP_URLS.poll;
    const LOGOUT_URL = window.BACKUP_URLS.logout;
    const LOGIN_URL = '/';
    const CSRF_TOKEN = window.BACKUP_URLS.csrf;
    const USER_ID = window.USER_ID;
    const PROGRESS_TOKEN = window.PROGRESS_TOKEN;
    const POLL_INTERVAL = 1500;

    const UI = {
        btnBackup: document.getElementById('btnBackup'),
        btnRestore: document.getElementById('btnRestore'),
        fileInput: document.getElementById('backupFileInput'),
        modal: document.getElementById('modalSuccess'),
        count: document.getElementById('countdown')
    };

    let pollTimer = null;
    let lastMsg = "";
    let currentPercent = 0;
    let isRestoreMode = false;
    let currentMode = "backup";
    let selectedFile = null;
    let currentPassword = "";

    const MSG_MAP = {
        "Iniciando": "Iniciando...",
        "Consultando manifiesto de seguridad": "Comprobando el respaldo...",
        "Exportando": "Respaldando la base de datos...",
        "Firmando": "Comprobando el respaldo...",
        "Empaquetando respaldo": "Empaquetando el respaldo...",
        "Protegiendo el respaldo": "Protegiendo el respaldo...",
        "Encriptando": "Protegiendo el respaldo...",
        "Asegurando": "Empaquetando archivos...",
        "Descargando": "Preparando la descarga...",
        "Desencriptando": "Abriendo el respaldo...",
        "Desofuscando": "Extrayendo los datos...",
        "Validando integridad": "Comprobando que el respaldo esté completo...",
        "Reseteando": "Preparando la base de datos...",
        "Importando": "Restaurando los datos...",
        "Restaurando": "Restaurando archivos...",
        "Purgando": "Limpiando archivos temporales...",
        "Listo": "Finalizado.",
        "Manifiesto de seguridad extraído": "Respaldo comprobado",
        "Datos internos extraídos": "Archivos extraídos",
        "Extracción completa": "Respaldo extraído correctamente"
    };

    function translate(raw) {
        if(!raw) return "...";
        const key = Object.keys(MSG_MAP).find(k => raw.includes(k));
        return key ? MSG_MAP[key] : raw;
    }

    function escaparHtmlLocal(texto) {
        return String(texto ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function getFileStyle(filename) {
        const ext = filename.split('.').pop().toLowerCase();
        const styles = {
            'png': { icon: '[IMG]', color: '#2ecc71' },
            'jpg': { icon: '[IMG]', color: '#2ecc71' },
            'jpeg': { icon: '[IMG]', color: '#2ecc71' },
            'gif': { icon: '[IMG]', color: '#2ecc71' },
            'webp': { icon: '[IMG]', color: '#2ecc71' },
            'avif': { icon: '[IMG]', color: '#2ecc71' },
            'pdf': { icon: '[PDF]', color: '#e74c3c' },
            'doc': { icon: '[DOC]', color: '#3498db' },
            'docx': { icon: '[DOC]', color: '#3498db' },
            'xls': { icon: '[XLS]', color: '#27ae60' },
            'xlsx': { icon: '[XLS]', color: '#27ae60' },
            'sql': { icon: '[SQL]', color: '#8e44ad' },
            'zip': { icon: '[ZIP]', color: '#9b59b6' }
        };
        return styles[ext] || { icon: '[ARCHIVO]', color: '#7f8c8d' };
    }

    function truncateFilename(filename, maxLen = 35) {
        if (filename.length <= maxLen) return filename;
        const ext = filename.split('.').pop();
        const name = filename.slice(0, maxLen - ext.length - 4) + "..." + ext;
        return name;
    }

    function getActiveUI() {
        if (currentMode === 'backup') {
            return {
                normal: document.getElementById('backupCardNormal'),
                progress: document.getElementById('backupCardProgress'),
                core: document.getElementById('spinning-core-backup'),
                check: document.getElementById('success-icon-backup'),
                bar: document.getElementById('p-bar-backup'),
                logs: document.getElementById('log-feed-backup'),
                status: document.getElementById('status-text-backup'),
                boxVolver: document.getElementById('boxVolverBackup'),
                btnVolver: document.getElementById('btnVolverBackup'),
                title: document.getElementById('title-progress-backup')
            };
        } else {
            return {
                normal: document.getElementById('restoreCardNormal'),
                progress: document.getElementById('restoreCardProgress'),
                core: document.getElementById('spinning-core-restore'),
                check: document.getElementById('success-icon-restore'),
                bar: document.getElementById('p-bar-restore'),
                logs: document.getElementById('log-feed-restore'),
                status: document.getElementById('status-text-restore'),
                boxVolver: document.getElementById('boxVolverRestore'),
                btnVolver: document.getElementById('btnVolverRestore'),
                title: document.getElementById('title-progress-restore')
            };
        }
    }

    function mostrarError(mensaje) {
        $('#uniConfirmTitle').text('Error');
        $('#uniConfirmMsg').text(mensaje);
        $('#uniConfirmSub').html('');
        const btn = document.getElementById('btnConfirmAction');
        const originalText = btn.innerText;
        btn.innerText = 'Aceptar';
        const originalCallback = confirmCallback;
        const restaurarModal = () => {
            btn.innerText = originalText;
            confirmCallback = originalCallback;
        };
        confirmCallback = () => {
            $('#universalConfirmModal').modal('hide');
        };
        $('#universalConfirmModal').one('hidden.bs.modal', restaurarModal);
        $('#universalConfirmModal').modal('show');
    }

    function addLog(msg, isError = false) {
        if (msg.includes("Simulando")) return;

        let friendly = translate(msg);
        let htmlContent = escaparHtmlLocal(friendly);

        if (msg.startsWith("Extrayendo ") || msg.startsWith("Comprimiendo ")) {
            const isComp = msg.startsWith("Comprimiendo ");
            const actionText = isComp ? "Comprimiendo " : "Extrayendo ";
            const fullFilename = msg.replace(actionText, "");
            const shortFilename = escaparHtmlLocal(truncateFilename(fullFilename));
            const { icon, color } = getFileStyle(fullFilename);
            htmlContent = `<span style="color: ${color}; font-weight: normal;">${icon} ${actionText}${shortFilename}</span>`;
        }

        const time = new Date().toLocaleTimeString().split(' ')[0];
        const active = getActiveUI();
        if (!active.logs) return;

        if (active.logs.firstChild && active.logs.firstChild.innerText.includes(friendly)) return;

        const item = document.createElement('div');
        item.className = 'log-item';
        item.innerHTML = `<span class="log-time">[${time}]</span> <span class="log-msg" style="${isError ? 'color:#ff0055; font-weight:bold;' : ''}">${htmlContent}</span>`;
        active.logs.prepend(item);

        if (active.status) {
            active.status.innerText = isError ? "ALERTA" : friendly.toUpperCase();
        }
    }

    function updateBar(pct) {
        if (pct < currentPercent) return;
        currentPercent = pct;
        const active = getActiveUI();
        if (active.bar) {
            active.bar.style.width = pct + "%";
            active.bar.innerText = Math.round(pct) + "%";
        }
    }

    function stopPolling(success, finalMsg, isHybridRequest = false) {
        if (pollTimer) clearInterval(pollTimer);
        pollTimer = null;
        updateBar(success ? 100 : currentPercent);
        const active = getActiveUI();

        if (isHybridRequest) {
            if (active.progress) active.progress.style.display = 'none';
            if (active.normal) active.normal.style.display = 'block';
            $('#lblFileNameRestore').text(selectedFile ? selectedFile.name : 'Archivo protegido');
            $('#inputPwdRestore').val('');
            $('#modalPasswordRestore').modal('show');
            return;
        }

        if (success) {
            if (active.core) active.core.style.display = 'none';
            if (active.check) active.check.style.display = 'block';
            if (active.status) {
                active.status.innerText = "COMPLETADO";
                active.status.style.background = "#059669";
            }
            if (active.bar) {
                active.bar.style.background = "#10b981";
                active.bar.innerText = "100%";
            }
            addLog(finalMsg || "Listo.");

            if (isRestoreMode) {
                UI.modal.style.display = 'flex';
                let s = 3;
                const interval = setInterval(() => {
                    s--;
                    if(UI.count) UI.count.innerText = s;
                    if(s <= 0) {
                        clearInterval(interval);
                        window.location.href = LOGIN_URL;
                    }
                }, 1000);
            } else {

                if (active.title) {
                    active.title.innerHTML = '<span class="text-success"><i class="fas fa-check-circle mr-1"></i> ¡Respaldo Descargado con Éxito!</span>';
                }
                if (active.boxVolver) active.boxVolver.style.display = 'block';
                if (UI.btnBackup) UI.btnBackup.disabled = false;
                if (UI.btnRestore) UI.btnRestore.disabled = false;
            }
        } else {
            if (active.status) {
                active.status.innerText = "ERROR";
                active.status.style.background = "#ff0055";
            }
            if (active.bar) active.bar.style.background = "#ff0055";
            if (active.core) active.core.style.animation = "none";
            addLog(finalMsg, true);
            if (active.boxVolver) active.boxVolver.style.display = 'block';
            if (UI.btnBackup) UI.btnBackup.disabled = false;
            if (UI.btnRestore) UI.btnRestore.disabled = false;
        }
    }

    async function poll() {
        try {
            const url = POLL_URL + "?t=" + Date.now() + "&token=" + encodeURIComponent(PROGRESS_TOKEN);
            const res = await fetch(url);
            const type = res.headers.get("content-type");

            if (!res.ok || (type && type.includes("html"))) {
                if (isRestoreMode && currentPercent >= 100) {
                    stopPolling(true, "Sistema restaurado");
                    return;
                }
                if (currentPercent < 90) {
                    updateBar(currentPercent + 1);
                }
                return;
            }

            const data = await res.json();
            const pct = parseInt(data.percent) || 0;
            const msg = data.message || "";
            const status = data.status || "";

            if (data.is_hybrid_request) {
                stopPolling(false, "", true);
                return;
            }

            if (status === "error" || (msg && msg.toLowerCase().includes("error"))) {
                stopPolling(false, msg);
                return;
            }

            if (msg && msg !== lastMsg) {
                addLog(msg);
                lastMsg = msg;
            }

            updateBar(pct);

            if (pct >= 100 || status === "finished" || msg.includes("Listo") || msg.includes("Finalizado")) {
                stopPolling(true, msg);
            }

        } catch (e) {
            if (isRestoreMode && currentPercent >= 100) {
                stopPolling(true, "Sistema restaurado");
            } else if (currentPercent < 95) {
                updateBar(currentPercent + 1);
            }
        }
    }

    function startProcess(mode, password = "") {
        currentMode = mode;
        isRestoreMode = (mode === 'restore');
        currentPassword = password;

        const active = getActiveUI();

        if (active.normal) $(active.normal).slideUp(200);
        if (active.progress) $(active.progress).slideDown(250);

        if (active.core) {
            active.core.style.display = 'block';
            active.core.style.animation = "";
        }
        if (active.check) active.check.style.display = 'none';
        if (active.logs) active.logs.innerHTML = '';
        if (active.boxVolver) active.boxVolver.style.display = 'none';

        if (active.title) {
            active.title.innerHTML = mode === 'backup' ? 'Creando respaldo' : 'Restaurando Sistema';
        }

        currentPercent = 0;
        lastMsg = "";

        if (active.bar) {
            active.bar.style.width = "0%";
            active.bar.innerText = "0%";
            active.bar.style.background = mode === 'backup'
                ? 'linear-gradient(90deg, #0052d4, #4364f7, #00eaff)'
                : 'linear-gradient(90deg, #ff0055, #ff9900, #00eaff)';
        }

        if (active.status) {
            active.status.innerText = "INICIANDO...";
            active.status.style.background = mode === 'backup' ? '#0055aa' : '#c00030';
        }

        if (UI.btnBackup) UI.btnBackup.disabled = true;
        if (UI.btnRestore) UI.btnRestore.disabled = true;

        addLog("Preparando...");

        if (pollTimer) clearInterval(pollTimer);
        pollTimer = setInterval(poll, POLL_INTERVAL);
    }

    let confirmCallback = null;

    function preguntar(titulo, mensaje, subtexto, tipo, cb) {
        let audio = document.getElementById("sound-confirm");
        if(audio) { audio.currentTime = 0; audio.play().catch(e=>console.log(e)); }

        $('#uniConfirmTitle').text(titulo);
        $('#uniConfirmMsg').text(mensaje);
        $('#uniConfirmSub').html(subtexto);
        confirmCallback = cb;
        $('#universalConfirmModal').modal('show');
    }

    const btnConfirmAct = document.getElementById('btnConfirmAction');
    if (btnConfirmAct) {
        btnConfirmAct.addEventListener('click', () => {
            $('#universalConfirmModal').modal('hide');
            if(confirmCallback) confirmCallback();
        });
    }

    $('#inputPwdBackup').on('input', function() {
        const btn = $('#btnConfirmarBackup');
        if ($(this).val().length > 0) {
            btn.html('<i class="fas fa-lock mr-1"></i> Continuar con clave');
        } else {
            btn.html('<i class="fas fa-rocket mr-1"></i> Continuar sin clave');
        }
    });

    $('#inputPwdRestore').on('input', function() {
        const btn = $('#btnConfirmarRestoreHibrido');
        if ($(this).val().length > 0) {
            btn.html('<i class="fas fa-unlock mr-1"></i> Continuar con clave');
        } else {
            btn.html('<i class="fas fa-key mr-1"></i> Continuar');
        }
    });

    const btnVolverBkp = document.getElementById('btnVolverBackup');
    if (btnVolverBkp) {
        btnVolverBkp.addEventListener('click', () => {
            $('#backupCardProgress').slideUp(200);
            $('#backupCardNormal').slideDown(250);
            const active = getActiveUI();
            if (active.title) active.title.innerHTML = 'Creando respaldo';
            if (active.check) active.check.style.display = 'none';
            if (active.boxVolver) active.boxVolver.style.display = 'none';
        });
    }

    const btnVolverRst = document.getElementById('btnVolverRestore');
    if (btnVolverRst) {
        btnVolverRst.addEventListener('click', () => {
            $('#restoreCardProgress').slideUp(200);
            $('#restoreCardNormal').slideDown(250);
            const active = getActiveUI();
            if (active.boxVolver) active.boxVolver.style.display = 'none';
        });
    }

    if (UI.btnBackup) {
        UI.btnBackup.addEventListener('click', (e) => {
            e.preventDefault();
            $('#inputPwdBackup').val('');
            $('#modalPasswordBackup').modal('show');
        });
    }

    const btnConfirmBkp = document.getElementById('btnConfirmarBackup');
    if (btnConfirmBkp) {
        btnConfirmBkp.addEventListener('click', () => {
            const pwd = document.getElementById('inputPwdBackup').value;
            if (pwd.length > 0 && pwd.length < 8) {
                mostrarError('La contraseña debe tener al menos 8 caracteres.');
                return;
            }
            $('#modalPasswordBackup').modal('hide');
            startProcess('backup', pwd);

            const form = document.createElement('form');
            form.method = 'POST';
            form.action = window.location.pathname;

            const csrfInput = document.createElement('input');
            csrfInput.type = 'hidden';
            csrfInput.name = 'csrfmiddlewaretoken';
            csrfInput.value = CSRF_TOKEN;
            form.appendChild(csrfInput);

            const bkpInput = document.createElement('input');
            bkpInput.type = 'hidden';
            bkpInput.name = 'backup';
            bkpInput.value = 'true';
            form.appendChild(bkpInput);

            if (pwd) {
                const pwdInput = document.createElement('input');
                pwdInput.type = 'hidden';
                pwdInput.name = 'password';
                pwdInput.value = pwd;
                form.appendChild(pwdInput);
            }

            document.body.appendChild(form);
            form.submit();
            setTimeout(() => {
                if (form.parentNode) form.parentNode.removeChild(form);
            }, 2500);
        });
    }

    if (UI.btnRestore) {
        UI.btnRestore.addEventListener('click', (e) => {
            e.preventDefault();
            if(!UI.fileInput.files.length) {
                mostrarError("Debes seleccionar un archivo de respaldo (.zip o .sql) primero.");
                return;
            }

            selectedFile = UI.fileInput.files[0];

            if (selectedFile.name.includes("HYBRID")) {
                $('#lblFileNameRestore').text(selectedFile.name);
                $('#inputPwdRestore').val('');
                $('#modalPasswordRestore').modal('show');
            } else {
                preguntar("Restauración de Sistema", "Restaurar: " + selectedFile.name, "<strong style='color:#ff0055;'>Esta acción reemplazará la base de datos con los datos del respaldo.</strong>", "danger", () => {
                    ejecutarRestauracion("");
                });
            }
        });
    }

    const btnConfirmRstHib = document.getElementById('btnConfirmarRestoreHibrido');
    if (btnConfirmRstHib) {
        btnConfirmRstHib.addEventListener('click', () => {
            const pwd = document.getElementById('inputPwdRestore').value;
            if(!pwd) {
                mostrarError("Debes ingresar la contraseña del archivo.");
                return;
            }
            $('#modalPasswordRestore').modal('hide');
            ejecutarRestauracion(pwd);
        });
    }

    function ejecutarRestauracion(password = "") {
        startProcess('restore', password);
        const formData = new FormData();
        formData.append('backup_file', selectedFile);
        formData.append('password', password);
        formData.append('csrfmiddlewaretoken', CSRF_TOKEN);

        const xhr = new XMLHttpRequest();
        xhr.open('POST', window.location.pathname, true);
        xhr.setRequestHeader('X-Requested-With', 'XMLHttpRequest');

        xhr.upload.onprogress = (e) => {
            if (e.lengthComputable) {
                const p = Math.round((e.loaded / e.total) * 10);
                updateBar(p);
                addLog(`Subiendo archivo: ${p}%`);
            }
        };

        xhr.onload = function() {
            if (xhr.status >= 200 && xhr.status < 300) {
                addLog("Archivo cargado al servidor. Desempaquetando...");
            } else {
                try {
                    const resp = JSON.parse(xhr.responseText);
                    stopPolling(false, resp.message || "Error al procesar archivo");
                } catch(err) {
                    stopPolling(false, "Error de comunicación con el servidor.");
                }
            }
        };

        xhr.onerror = function() {
            stopPolling(false, "Fallo crítico en la conexión de subida.");
        };

        xhr.send(formData);
    }

});

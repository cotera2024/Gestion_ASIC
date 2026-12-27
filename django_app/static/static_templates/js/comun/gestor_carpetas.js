(function (window, $) {
    'use strict';

    function esc(v) {
        if (typeof window.escaparHtml === 'function') return window.escaparHtml(v);
        if (v === null || v === undefined) return '';
        return String(v)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function leerEstadoInicial(scriptId) {
        const el = document.getElementById(scriptId || 'gestor-estado-inicial');
        if (!el) return null;
        try {
            const parsed = JSON.parse(el.textContent || '{}');
            if (parsed && Array.isArray(parsed.carpetas) && Array.isArray(parsed.items)) {
                return parsed;
            }
        } catch (e) {
            console.warn('No se pudo leer el estado inicial del gestor:', e);
        }
        return null;
    }

    function avisarSeguro(msg, tipo) {
        if (typeof window.avisar === 'function') {
            window.avisar(msg, tipo || 'info');
        } else if (typeof window.showToast === 'function') {
            window.showToast(msg, tipo || 'info');
        }
    }

    function confirmarSeguro(msg, opts) {
        if (typeof window.asicConfirm === 'function') {
            return window.asicConfirm(msg, opts || {});
        }
        return Promise.resolve(window.confirm(msg));
    }

    window.crearGestorCarpetas = function crearGestorCarpetas(cfg) {
        const modo = cfg.modo || 'pc';
        const tipoItem = cfg.tipoItem || 'documento';
        const urls = cfg.urls || {};
        const selectores = cfg.selectores || {};
        const etiquetas = cfg.etiquetas || {};

        const estadoInicial = leerEstadoInicial(cfg.estadoScriptId || 'gestor-estado-inicial') || {
            version: '',
            carpetas: [],
            items: [],
        };

        const state = {
            version: String(estadoInicial.version || ''),
            carpetas: estadoInicial.carpetas.map(normalizarCarpeta),
            items: estadoInicial.items.map(normalizarItem),
            carpetaFondo: 'TODOS',
            carpetaModal: '0',
            filtroTexto: '',
            modoPapelera: false,
            editandoCarpetaId: null,
            modalAbierto: false,
            reabrirGestorAlCerrarForm: false,
            ultimoSyncTs: Date.now(),
            sincronizando: false,
            movimientosEnCurso: new Set(),
        };

        if (cfg.persistirCarpetaKey) {
            try {
                const saved = localStorage.getItem(cfg.persistirCarpetaKey);
                if (saved && (saved === 'TODOS' || saved === '0' || buscarCarpetaActiva(saved))) {
                    state.carpetaFondo = String(saved);
                }
            } catch (e) {}
        }

        function normalizarCarpeta(c) {
            return {
                id: String(c.id),
                nombre: String(c.nombre || 'Carpeta'),
                icono: String(c.icono || 'fa-folder'),
                en_papelera: Boolean(c.en_papelera),
            };
        }

        function normalizarItem(it) {
            const obj = {
                id: String(it.id),
                nombre: String(it.nombre || 'Elemento'),
                fecha: String(it.fecha || '--/--'),
                folder_id: it.folder_id ? String(it.folder_id) : '0',
                en_papelera: Boolean(it.en_papelera),
            };
            if (typeof it.es_editable !== 'undefined') {
                obj.es_editable = Boolean(it.es_editable);
            }
            return obj;
        }

        function buscarCarpeta(id) {
            const s = String(id);
            return state.carpetas.find(c => c.id === s) || null;
        }

        function buscarCarpetaActiva(id) {
            const c = buscarCarpeta(id);
            return c && !c.en_papelera ? c : null;
        }

        function buscarItem(id) {
            const s = String(id);
            return state.items.find(it => it.id === s) || null;
        }

        function calcularContadores() {
            const porCarpeta = {};
            let totalActivos = 0;
            let sinOrganizar = 0;
            let enPapelera = 0;

            state.items.forEach(it => {
                if (it.en_papelera) {
                    enPapelera += 1;
                    return;
                }
                totalActivos += 1;
                const f = it.folder_id || '0';
                if (f === '0') {
                    sinOrganizar += 1;
                } else {
                    porCarpeta[f] = (porCarpeta[f] || 0) + 1;
                }
            });

            state.carpetas.forEach(c => {
                if (c.en_papelera) enPapelera += 1;
            });

            return { totalActivos, sinOrganizar, enPapelera, porCarpeta };
        }

        function asegurarEstadoValido() {
            if (state.carpetaFondo !== 'TODOS' && state.carpetaFondo !== '0' && !buscarCarpetaActiva(state.carpetaFondo)) {
                state.carpetaFondo = 'TODOS';
                if (cfg.persistirCarpetaKey) {
                    try { localStorage.setItem(cfg.persistirCarpetaKey, 'TODOS'); } catch (e) {}
                }
            }
            if (!state.modoPapelera && state.carpetaModal !== '0' && !buscarCarpetaActiva(state.carpetaModal)) {
                state.carpetaModal = '0';
            }
        }

        function verificarVisorAbierto() {
            if (typeof cfg.getItemAbiertoId !== 'function' || typeof cfg.onCerrarVisor !== 'function') return;
            const abierto = cfg.getItemAbiertoId();
            if (!abierto) return;
            const it = buscarItem(abierto);
            if (!it || it.en_papelera) {
                cfg.onCerrarVisor();
            }
        }

        function renderCarruselCarpetas(contadores) {
            const $carrusel = $(selectores.carruselCarpetas || '#mainFolderCarousel');
            if (!$carrusel.length) return;

            const $btnGen = $(selectores.btnGeneral || '.btn-general');
            $btnGen.each(function () {
                const $b = $(this);
                let $badge = $b.find('.asic-count-badge');
                if (!$badge.length) {
                    $badge = $('<span class="asic-count-badge"></span>');
                    $b.append($badge);
                }
                $badge.text(contadores.totalActivos);
                $b.toggleClass('active', state.carpetaFondo === 'TODOS');
            });

            $carrusel.find('.btn-folder').remove();
            const carpetasActivas = state.carpetas.filter(c => !c.en_papelera);
            const html = carpetasActivas.map(c => {
                const idEsc = esc(c.id);
                const nomEsc = esc(c.nombre);
                const icoEsc = esc(c.icono);
                const cnt = contadores.porCarpeta[c.id] || 0;
                const activeCls = state.carpetaFondo === c.id ? ' active' : '';
                return `<div class="btn-folder${activeCls}" id="btn_folder_${idEsc}" data-id="${idEsc}" title="Carpeta: ${nomEsc}"><i class="fas ${icoEsc}"></i> <span>${nomEsc}</span><span class="asic-count-badge">${cnt}</span></div>`;
            }).join('');
            $carrusel.append(html);

            const $selImport = $('#selectCategoriaImportar');
            if ($selImport.length) {
                const valPrev = $selImport.val() || '0';
                $selImport.empty().append('<option value="0">General (Sin carpeta específica)</option>');
                carpetasActivas.forEach(c => {
                    $selImport.append(`<option value="${esc(c.id)}">${esc(c.nombre)}</option>`);
                });
                $selImport.val($selImport.find(`option[value="${valPrev}"]`).length ? valPrev : '0');
            }
        }

        function renderCarruselTarjetas() {
            const $wrap = $(selectores.carruselTarjetas);
            if (!$wrap.length) return;

            const abiertoId = typeof cfg.getItemAbiertoId === 'function' ? String(cfg.getItemAbiertoId() || '') : '';
            const q = (state.filtroTexto || '').trim().toLowerCase();
            const visibles = state.items.filter(it => {
                if (it.en_papelera) return false;
                if (q && !String(it.nombre || '').toLowerCase().includes(q)) return false;
                if (state.carpetaFondo === 'TODOS') return true;
                if (state.carpetaFondo === '0') return !it.folder_id || it.folder_id === '0';
                return it.folder_id === state.carpetaFondo;
            });

            const $alert = $wrap.find('#noDataAlert').detach();
            $wrap.empty();

            visibles.forEach(it => {
                const isSelected = Boolean(abiertoId && abiertoId === it.id);
                $wrap.append(cfg.renderCardHtml(it, isSelected));
            });

            if ($alert.length) {
                $alert.toggle(visibles.length === 0);
                $wrap.append($alert);
            } else {
                const textoVacio = esc(etiquetas.textoSinVisibles || 'No hay elementos visibles en esta carpeta.');
                $wrap.append(`<div id="noDataAlert" class="alert alert-light w-100 text-center text-muted" style="display:${visibles.length === 0 ? 'block' : 'none'};">${textoVacio}</div>`);
            }
        }

        function actualizarBadgeZona($zona, valor, esPeligro) {
            if (!$zona.length) return;
            let $b = $zona.find('.asic-zone-badge');
            if (!$b.length) {
                $b = $(`<span class="asic-zone-badge${esPeligro ? ' asic-zone-badge-danger' : ''}"></span>`);
                $zona.append($b);
            }
            if (esPeligro) {
                $b.text(valor).toggle(valor > 0);
            } else {
                $b.text(valor).show();
            }
        }

        function renderModalCarpetas(contadores) {
            const $cont = $(selectores.contenedorCarpetasModal);
            if (!$cont.length) return;

            actualizarBadgeZona($('#modalGestor .general-zone'), contadores.sinOrganizar, false);
            actualizarBadgeZona($('#modalGestor .trash-zone'), contadores.enPapelera, true);

            $cont.find('.draggable-folder').remove();
            const carpetasActivas = state.carpetas.filter(c => !c.en_papelera);

            const html = carpetasActivas.map(c => {
                const idEsc = esc(c.id);
                const nomEsc = esc(c.nombre);
                const icoEsc = esc(c.icono);
                const cnt = contadores.porCarpeta[c.id] || 0;
                const activeCls = (!state.modoPapelera && state.carpetaModal === c.id) ? ' active-view' : '';

                if (modo === 'mobile') {
                    return `
                        <div class="drop-zone draggable-folder shadow-sm${activeCls}"
                             id="drop_folder_${idEsc}"
                             data-type="carpeta"
                             data-id="${idEsc}"
                             data-folder="${idEsc}"
                             data-nombre="${nomEsc}"
                             data-icon="${icoEsc}">
                            <button type="button" class="btn-edit-folder" data-id="${idEsc}" title="Renombrar o cambiar icono">
                                <i class="fas fa-pen"></i>
                            </button>
                            <button type="button" class="btn-delete-folder" data-id="${idEsc}" title="Mover carpeta a papelera">
                                <i class="fas fa-times"></i>
                            </button>
                            <i class="fas ${icoEsc} fa-2x mb-1 text-warning folder-icon"></i>
                            <span class="folder-name text-truncate w-100 font-weight-bold text-dark" style="font-size: 0.72rem;">${nomEsc}</span>
                            <span class="asic-zone-badge">${cnt}</span>
                        </div>
                    `;
                }

                return `
                    <div class="drop-zone draggable-folder${activeCls}"
                         id="drop_folder_${idEsc}"
                         draggable="true"
                         data-type="carpeta"
                         data-id="${idEsc}"
                         data-folder="${idEsc}"
                         data-nombre="${nomEsc}"
                         data-icon="${icoEsc}"
                         title="${nomEsc} (${cnt})">
                        <button type="button" class="btn-edit-folder" data-id="${idEsc}" title="Renombrar o cambiar icono">
                            <i class="fas fa-pen"></i>
                        </button>
                        <i class="fas ${icoEsc} fa-2x mb-1 text-warning"></i>
                        <span class="folder-label-text">${nomEsc}</span>
                        <span class="asic-zone-badge">${cnt}</span>
                    </div>
                `;
            }).join('');

            const $noFolders = $cont.find('#noUserFoldersMsg');
            if ($noFolders.length) {
                $noFolders.before(html);
                $noFolders.toggle(carpetasActivas.length === 0);
            } else {
                $cont.append(html);
            }
        }

        function renderModalPool() {
            const $pool = $('#poolVisualizador');
            if (!$pool.length) return;

            const esPap = state.modoPapelera;
            $('#controlsPapelera').toggle(esPap);

            const $zonaRestaurar = $(selectores.zonaRestaurar);
            if ($zonaRestaurar.length) {
                if (esPap) {
                    if (modo === 'mobile') $zonaRestaurar.stop(true, true).css('display', 'block').show();
                    else $zonaRestaurar.css('display', 'flex').show();
                } else {
                    $zonaRestaurar.hide();
                }
            }
            if (modo === 'mobile') {
                if (esPap) $('.carpetas-section').stop(true, true).hide();
                else $('.carpetas-section').stop(true, true).show();
            } else if (cfg.ocultarCarpetasEnPapelera) {
                $('#modalGestor .draggable-folder').toggle(!esPap);
            }

            let tituloHtml;
            if (esPap) {
                tituloHtml = '<i class="fas fa-trash-alt mr-2 text-danger"></i>Papelera';
            } else if (state.carpetaModal === '0') {
                tituloHtml = '<i class="fas fa-folder-open mr-2"></i>Viendo: General';
            } else {
                const c = buscarCarpetaActiva(state.carpetaModal);
                const nom = c ? c.nombre : 'General';
                tituloHtml = `<i class="fas fa-folder-open mr-2"></i>Viendo: ${esc(nom)}`;
            }
            $('#tituloVistaGestor').html(tituloHtml);

            $('#modalGestor .drop-zone, #modalGestor .drop-zone-fixed, #modalGestor .draggable-folder').removeClass('active-view');
            if (esPap) {
                $('#modalGestor .trash-zone').addClass('active-view');
            } else if (state.carpetaModal === '0') {
                $('#modalGestor .general-zone').addClass('active-view');
            } else {
                $(`#drop_folder_${state.carpetaModal}`).addClass('active-view');
            }

            const $empty = $pool.find(selectores.emptyMsg || '#emptyMsg, #emptyFolderMsg').detach();
            $pool.empty();

            let totalVisibles = 0;
            const iconoItemActivo = tipoItem === 'planilla'
                ? (modo === 'mobile' ? 'fa-file-invoice text-primary fa-2x mb-1' : 'fa-file-alt text-primary')
                : (modo === 'mobile' ? 'fa-file-alt text-primary fa-2x mb-1' : 'fa-file-alt text-primary');
            const iconoItemPapelera = tipoItem === 'planilla'
                ? (modo === 'mobile' ? 'fa-file-invoice text-danger fa-2x mb-1' : 'fa-file-excel text-danger')
                : (modo === 'mobile' ? 'fa-file-alt text-danger fa-2x mb-1' : 'fa-file-alt text-danger');
            const restoreIcon = modo === 'mobile' ? 'fa-trash-restore-alt' : 'fa-undo';
            const spanCls = modo === 'mobile'
                ? 'text-truncate w-100 font-weight-bold text-dark doc-title'
                : 'text-truncate w-100 mt-1';
            const spanStyle = modo === 'mobile' ? ' style="font-size: 0.7rem;"' : '';

            if (esPap) {

                state.carpetas.filter(c => c.en_papelera).forEach(c => {
                    totalVisibles += 1;
                    const idEsc = esc(c.id), nomEsc = esc(c.nombre), icoEsc = esc(c.icono);
                    const iconCls = modo === 'mobile' ? `${icoEsc} text-danger fa-2x mb-1` : `${icoEsc} text-danger`;
                    $pool.append(`
                        <div class="drag-item item-papelera is-deleted"
                             id="drag_folder_trash_${idEsc}"
                             draggable="true"
                             data-type="carpeta"
                             data-id="${idEsc}"
                             data-nombre="${nomEsc}"
                             data-icon="${icoEsc}"
                             data-folder="papelera"
                             style="display:flex;">
                            <button type="button" class="btn-quick-restore" data-type="carpeta" data-id="${idEsc}" title="Restaurar"><i class="fas ${restoreIcon}"></i></button>
                            <button type="button" class="btn-delete-permanent" data-type="carpeta" data-id="${idEsc}" title="Eliminar definitivamente"><i class="fas fa-times"></i></button>
                            <i class="fas ${iconCls}"></i>
                            <span class="${spanCls}"${spanStyle} title="${nomEsc}">${nomEsc}</span>
                        </div>
                    `);
                });

                state.items.filter(it => it.en_papelera).forEach(it => {
                    totalVisibles += 1;
                    const idEsc = esc(it.id), nomEsc = esc(it.nombre), fEsc = esc(it.folder_id || '0');
                    const domId = tipoItem === 'planilla' ? `modal_item_p_${idEsc}` : `drag_doc_${idEsc}`;
                    $pool.append(`
                        <div class="drag-item item-papelera is-deleted"
                             id="${domId}"
                             draggable="true"
                             data-type="${esc(tipoItem)}"
                             data-id="${idEsc}"
                             data-nombre="${nomEsc}"
                             data-prev-folder="${fEsc}"
                             data-folder="papelera"
                             style="display:flex;">
                            <button type="button" class="btn-quick-restore" data-type="${esc(tipoItem)}" data-id="${idEsc}" title="Restaurar"><i class="fas ${restoreIcon}"></i></button>
                            <button type="button" class="btn-delete-permanent" data-type="${esc(tipoItem)}" data-id="${idEsc}" title="Eliminar definitivamente"><i class="fas fa-times"></i></button>
                            <i class="fas ${iconoItemPapelera}"></i>
                            <span class="${spanCls}"${spanStyle} title="${nomEsc}">${nomEsc}</span>
                        </div>
                    `);
                });
            } else {
                const itemsCarpeta = state.items.filter(it => {
                    if (it.en_papelera) return false;
                    if (state.carpetaModal === '0') return !it.folder_id || it.folder_id === '0';
                    return it.folder_id === state.carpetaModal;
                });

                itemsCarpeta.forEach(it => {
                    totalVisibles += 1;
                    const idEsc = esc(it.id), nomEsc = esc(it.nombre), fEsc = esc(it.folder_id || '0');
                    const domId = tipoItem === 'planilla' ? `modal_item_p_${idEsc}` : `drag_doc_${idEsc}`;
                    $pool.append(`
                        <div class="drag-item item-activo"
                             id="${domId}"
                             draggable="true"
                             data-type="${esc(tipoItem)}"
                             data-id="${idEsc}"
                             data-nombre="${nomEsc}"
                             data-prev-folder="${fEsc}"
                             data-folder="${fEsc}"
                             style="display:flex;">
                            <i class="fas ${iconoItemActivo}"></i>
                            <span class="${spanCls}"${spanStyle} title="${nomEsc}">${nomEsc}</span>
                        </div>
                    `);
                });
            }

            if ($('#badgeTotalItems').length) {
                $('#badgeTotalItems').text(totalVisibles);
            }

            if ($empty.length) {
                $empty.toggle(totalVisibles === 0);
                if (totalVisibles === 0 && modo === 'mobile') {
                    $empty.find('p').text(esPap ? 'Papelera vacía' : 'Carpeta vacía');
                    $empty.find('small').text(esPap ? 'No hay elementos en la papelera' : (etiquetas.textoVacioCarpeta || 'Arrastra elementos hacia esta carpeta'));
                }
                $pool.append($empty);
            } else if (totalVisibles === 0) {
                $pool.append(`<div id="emptyMsg" class="w-100 text-center text-muted py-4"><i class="fas fa-inbox fa-2x mb-2 opacity-50"></i><br>${esPap ? 'Papelera vacía' : 'Carpeta vacía'}</div>`);
            }
        }

        const touchDrag = {
            activo: false,
            timer: null,
            origen: null,
            ghost: null,
            tipo: null,
            id: null,
            folderOrigen: '0',
            esPapelera: false,
            startX: 0,
            startY: 0,
            offsetX: 0,
            offsetY: 0,
            ultimoX: 0,
            ultimoY: 0,
            rafId: null,
            zonaActual: null,
            bloquearClickHasta: 0,
        };

        function bloquearRecargaNativa(habilitada) {
            try {
                if (window.ASICNativo && typeof window.ASICNativo.habilitarRecarga === 'function') {
                    window.ASICNativo.habilitarRecarga(Boolean(habilitada));
                }
            } catch (e) {}
        }

        function puedeSoltarEn(tipo, folderOrigen, esPapelera, $destino) {
            if (!$destino || !$destino.length) return false;
            const tf = String($destino.attr('data-folder') || '');
            if (!tf) return false;
            const isRestore = tf === 'restaurar';
            if (isRestore) return esPapelera;
            if (tf === 'papelera') return !esPapelera;
            if (tipo === 'carpeta') return false;
            if (tipo === tipoItem) {
                if (esPapelera) return false;
                return String(folderOrigen || '0') !== tf;
            }
            return false;
        }

        function limpiarArrastreTactil() {
            if (touchDrag.timer) {
                clearTimeout(touchDrag.timer);
                touchDrag.timer = null;
            }
            if (touchDrag.rafId) {
                cancelAnimationFrame(touchDrag.rafId);
                touchDrag.rafId = null;
            }
            if (touchDrag.ghost && touchDrag.ghost.parentNode) {
                touchDrag.ghost.parentNode.removeChild(touchDrag.ghost);
            }
            document.querySelectorAll('.asic-touch-ghost').forEach(el => el.remove());
            if (touchDrag.origen) {
                touchDrag.origen.style.opacity = '';
            }
            if (touchDrag.zonaActual) {
                touchDrag.zonaActual.removeClass('drop-zone-hovered hovered');
                touchDrag.zonaActual = null;
            }
            $('#modalGestor .drop-zone-hovered, #modalGestor .hovered').removeClass('drop-zone-hovered hovered');
            document.body.classList.remove('asic-touch-dragging');
            if (!state.modoPapelera) {
                $(selectores.zonaRestaurar).hide();
            }
            touchDrag.activo = false;
            touchDrag.origen = null;
            touchDrag.ghost = null;
            touchDrag.tipo = null;
            touchDrag.id = null;
        }

        function actualizarPosicionGhost(x, y) {
            if (!touchDrag.ghost) return;
            const tx = Math.round(x - touchDrag.offsetX);
            const ty = Math.round(y - touchDrag.offsetY);
            touchDrag.ghost.style.transform = `translate3d(${tx}px, ${ty}px, 0) scale(1.04)`;
        }

        function detectarZonaDestino(x, y) {
            const el = document.elementFromPoint(x, y);
            if (!el) return null;
            const zonaEl = el.closest('#modalGestor .drop-zone, #modalGestor .drop-zone-fixed, #modalGestor .restore-big-zone, #modalGestor .draggable-folder');
            if (!zonaEl || zonaEl === touchDrag.origen) return null;
            const $zona = $(zonaEl);
            return puedeSoltarEn(touchDrag.tipo, touchDrag.folderOrigen, touchDrag.esPapelera, $zona) ? $zona : null;
        }

        function activarArrastreTactil(el, x, y) {
            const rect = el.getBoundingClientRect();
            const $el = $(el);
            touchDrag.activo = true;
            touchDrag.origen = el;
            touchDrag.tipo = $el.attr('data-type') || ($el.hasClass('draggable-folder') ? 'carpeta' : tipoItem);
            touchDrag.id = $el.attr('data-id');
            touchDrag.folderOrigen = String($el.attr('data-folder') || '0');
            touchDrag.esPapelera = $el.hasClass('item-papelera') || $el.hasClass('is-deleted') || touchDrag.folderOrigen === 'papelera';
            touchDrag.offsetX = Math.min(Math.max(x - rect.left, 16), rect.width - 16);
            touchDrag.offsetY = Math.min(Math.max(y - rect.top, 16), rect.height - 16);
            touchDrag.ultimoX = x;
            touchDrag.ultimoY = y;

            const ghost = el.cloneNode(true);
            ghost.removeAttribute('id');
            ghost.classList.add('asic-touch-ghost');
            ghost.style.width = `${Math.round(rect.width)}px`;
            ghost.style.height = `${Math.round(rect.height)}px`;
            document.body.appendChild(ghost);
            touchDrag.ghost = ghost;
            actualizarPosicionGhost(x, y);

            el.style.opacity = '0.32';
            document.body.classList.add('asic-touch-dragging');

            if (touchDrag.esPapelera || state.modoPapelera) {
                $(selectores.zonaRestaurar).stop(true, true).css('display', 'block').show();
            }
            try {
                if (window.ASIC_vibrar) window.ASIC_vibrar('light');
                else if (navigator.vibrate) navigator.vibrate(20);
            } catch (e) {}
        }

        function onModalTouchStart(e) {
            if (modo !== 'mobile' || !state.modalAbierto) return;
            if (!e.touches || e.touches.length !== 1) return;
            const target = e.target;
            if (!target || target.closest('button, input, textarea, select, .btn-edit-folder, .btn-delete-folder, .btn-quick-restore, .btn-delete-permanent')) {
                return;
            }
            const draggableEl = target.closest('#modalGestor .drag-item, #modalGestor .draggable-folder');
            if (!draggableEl) return;

            limpiarArrastreTactil();
            const t = e.touches[0];
            touchDrag.startX = t.clientX;
            touchDrag.startY = t.clientY;
            touchDrag.ultimoX = t.clientX;
            touchDrag.ultimoY = t.clientY;

            touchDrag.timer = setTimeout(function () {
                touchDrag.timer = null;
                activarArrastreTactil(draggableEl, touchDrag.ultimoX, touchDrag.ultimoY);
            }, 160);
        }

        function onModalTouchMove(e) {
            if (modo !== 'mobile' || !state.modalAbierto) return;
            if (!e.touches || e.touches.length !== 1) return;
            const t = e.touches[0];
            touchDrag.ultimoX = t.clientX;
            touchDrag.ultimoY = t.clientY;

            if (!touchDrag.activo) {
                if (touchDrag.timer) {
                    const dx = Math.abs(t.clientX - touchDrag.startX);
                    const dy = Math.abs(t.clientY - touchDrag.startY);
                    if (dx > 10 || dy > 10) {
                        clearTimeout(touchDrag.timer);
                        touchDrag.timer = null;
                    }
                }
                return;
            }

            e.preventDefault();
            const cx = t.clientX;
            const cy = t.clientY;
            if (!touchDrag.rafId) {
                touchDrag.rafId = requestAnimationFrame(function () {
                    touchDrag.rafId = null;
                    if (!touchDrag.activo) return;
                    actualizarPosicionGhost(cx, cy);
                    const $nuevaZona = detectarZonaDestino(cx, cy);
                    if (touchDrag.zonaActual && (!$nuevaZona || touchDrag.zonaActual[0] !== $nuevaZona[0])) {
                        touchDrag.zonaActual.removeClass('drop-zone-hovered hovered');
                        touchDrag.zonaActual = null;
                    }
                    if ($nuevaZona && (!touchDrag.zonaActual || touchDrag.zonaActual[0] !== $nuevaZona[0])) {
                        $nuevaZona.addClass('drop-zone-hovered hovered');
                        touchDrag.zonaActual = $nuevaZona;
                    }
                });
            }
        }

        function onModalTouchEnd(e) {
            if (modo !== 'mobile') return;
            if (touchDrag.timer) {
                clearTimeout(touchDrag.timer);
                touchDrag.timer = null;
            }
            if (!touchDrag.activo) return;

            const t = (e.changedTouches && e.changedTouches[0]) ? e.changedTouches[0] : { clientX: touchDrag.ultimoX, clientY: touchDrag.ultimoY };
            const $destino = touchDrag.zonaActual || detectarZonaDestino(t.clientX, t.clientY);
            const tipo = touchDrag.tipo;
            const id = touchDrag.id;
            const $origen = touchDrag.origen ? $(touchDrag.origen) : null;

            touchDrag.bloquearClickHasta = Date.now() + 350;
            limpiarArrastreTactil();

            if ($destino && $destino.length && id) {
                const dest = $destino.attr('data-folder');
                moverElemento(tipo, id, dest, $origen);
            }
        }

        function onModalTouchCancel() {
            if (modo !== 'mobile') return;
            limpiarArrastreTactil();
        }

        function vincularEventosTactilesModal(habilitar) {
            if (modo !== 'mobile') return;
            const modalEl = document.getElementById('modalGestor');
            if (!modalEl) return;
            modalEl.removeEventListener('touchstart', onModalTouchStart, { passive: true });
            modalEl.removeEventListener('touchmove', onModalTouchMove, { passive: false });
            modalEl.removeEventListener('touchend', onModalTouchEnd, { passive: true });
            modalEl.removeEventListener('touchcancel', onModalTouchCancel, { passive: true });
            window.removeEventListener('blur', onModalTouchCancel);

            if (habilitar) {
                modalEl.addEventListener('touchstart', onModalTouchStart, { passive: true });
                modalEl.addEventListener('touchmove', onModalTouchMove, { passive: false });
                modalEl.addEventListener('touchend', onModalTouchEnd, { passive: true });
                modalEl.addEventListener('touchcancel', onModalTouchCancel, { passive: true });
                window.addEventListener('blur', onModalTouchCancel);
            }
        }

        function destruirDragAndDrop() {
            limpiarArrastreTactil();
            try { $('#modalGestor .drag-item, #modalGestor .draggable-folder').draggable('destroy'); } catch (e) {}
            try { $('#modalGestor .drop-zone, #modalGestor .drop-zone-fixed, #modalGestor .restore-big-zone, #modalGestor .draggable-folder').droppable('destroy'); } catch (e) {}
        }

        function vincularDragAndDrop() {
            if (!state.modalAbierto) return;
            destruirDragAndDrop();
            if (modo === 'mobile') return;
            if (!$.fn.draggable || !$.fn.droppable) return;

            const cancelSel = 'input,textarea,button,select,option,.btn-delete-permanent,.btn-quick-restore,.btn-delete-folder,.btn-edit-folder';

            $('#modalGestor .drag-item').draggable({
                revert: 'invalid',
                helper: 'clone',
                zIndex: 10050,
                appendTo: 'body',
                cursor: 'grabbing',
                refreshPositions: true,
                cancel: cancelSel,
                start: function (e, u) {
                    $(u.helper).addClass('shadow-lg border-primary bg-white p-2 rounded').css({
                        'pointer-events': 'none',
                        'touch-action': 'none',
                        'z-index': 10050,
                    });
                    if ($(this).hasClass('item-papelera') || state.modoPapelera) {
                        const $z = $(selectores.zonaRestaurar);
                        if (modo === 'mobile') $z.stop(true, true).css('display', 'block').show();
                        else $z.css('display', 'flex').show();
                    }
                },
                stop: function () {
                    if (!state.modoPapelera) {
                        $(selectores.zonaRestaurar).hide();
                    }
                },
            });

            $('#modalGestor .draggable-folder').draggable({
                revert: 'invalid',
                helper: 'clone',
                zIndex: 10050,
                appendTo: 'body',
                cursor: 'grabbing',
                refreshPositions: true,
                cancel: cancelSel,
                start: function (e, u) {
                    $(u.helper).addClass('shadow-lg border-warning bg-white p-2 rounded').css({
                        'pointer-events': 'none',
                        'touch-action': 'none',
                        'z-index': 10050,
                    });
                },
            });

            $('#modalGestor .drop-zone, #modalGestor .drop-zone-fixed, #modalGestor .restore-big-zone, #modalGestor .draggable-folder').droppable({
                accept: function (d) {
                    const t = d.attr('data-type') || (d.hasClass('draggable-folder') ? 'carpeta' : tipoItem);
                    const tf = String($(this).attr('data-folder') || '');
                    const isRestore = tf === 'restaurar';
                    const isDeleted = d.hasClass('item-papelera') || d.hasClass('is-deleted') || String(d.attr('data-folder') || '') === 'papelera';

                    if (isRestore) return isDeleted;
                    if (tf === 'papelera') return !isDeleted;
                    if (t === 'carpeta') return false;
                    if (t === tipoItem) {
                        if (isDeleted) return false;
                        return String(d.attr('data-folder') || '0') !== tf;
                    }
                    return false;
                },
                hoverClass: 'drop-zone-hovered hovered',
                tolerance: modo === 'mobile' ? 'touch' : 'pointer',
                drop: function (e, u) {
                    const dest = $(this).attr('data-folder');
                    const tipo = u.draggable.attr('data-type') || (u.draggable.hasClass('draggable-folder') ? 'carpeta' : tipoItem);
                    const id = u.draggable.attr('data-id');
                    moverElemento(tipo, id, dest, u.draggable);
                },
            });
        }

        function render() {
            asegurarEstadoValido();
            const contadores = calcularContadores();
            renderCarruselCarpetas(contadores);
            renderCarruselTarjetas();
            renderModalCarpetas(contadores);
            renderModalPool();
            vincularDragAndDrop();
        }

        function filtrarFondo(fid) {
            state.carpetaFondo = String(fid || 'TODOS');
            if (cfg.persistirCarpetaKey) {
                try { localStorage.setItem(cfg.persistirCarpetaKey, state.carpetaFondo); } catch (e) {}
            }
            asegurarEstadoValido();
            const contadores = calcularContadores();
            renderCarruselCarpetas(contadores);
            renderCarruselTarjetas();
            if (typeof cfg.onCarpetaFondoCambiada === 'function') {
                cfg.onCarpetaFondoCambiada(state.carpetaFondo);
            }
        }

        function filtrarTexto(texto) {
            state.filtroTexto = String(texto || '');
            renderCarruselTarjetas();
        }

        function verContenidoCarpeta(fid) {
            state.modoPapelera = false;
            state.carpetaModal = String(fid || '0');
            renderModalCarpetas(calcularContadores());
            renderModalPool();
            vincularDragAndDrop();
        }

        function verPapelera() {
            state.modoPapelera = true;
            state.carpetaModal = 'papelera';
            renderModalCarpetas(calcularContadores());
            renderModalPool();
            vincularDragAndDrop();
        }

        function moverElemento(itemType, itemId, dest, $el) {
            if (!itemId) return;
            itemId = String(itemId);
            const lockKey = `${itemType}:${itemId}`;
            if (state.movimientosEnCurso.has(lockKey)) return;
            state.movimientosEnCurso.add(lockKey);

            if ($el && $el.length) $el.css('opacity', '0.35');

            $.post(urls.mover, {
                tipo: itemType,
                item_id: itemId,
                destino: dest,
                csrfmiddlewaretoken: window.CSRF_TOKEN,
            })
                .done(function (res) {
                    if ($el && $el.length) $el.css('opacity', '1');
                    if (!res || res.status !== 'ok') {
                        avisarSeguro('Error: ' + ((res && res.msg) || 'No se pudo completar la operación'), 'danger');
                        return;
                    }
                    if (res.version) state.version = String(res.version);

                    if (dest === 'papelera') {
                        if (itemType === 'carpeta') {
                            const c = buscarCarpeta(itemId);
                            if (c) c.en_papelera = true;
                            const hijosIds = new Set((res.item_ids || []).map(String));
                            state.items.forEach(it => {
                                if (it.folder_id === itemId || hijosIds.has(it.id)) {
                                    it.en_papelera = true;
                                }
                            });
                        } else {
                            const it = buscarItem(itemId);
                            if (it) it.en_papelera = true;
                        }
                        verificarVisorAbierto();
                    } else if (dest === 'restaurar') {
                        if (itemType === 'carpeta') {
                            const c = buscarCarpeta(itemId);
                            if (c) {
                                c.en_papelera = false;
                                if (res.nombre) c.nombre = res.nombre;
                                if (res.icono) c.icono = res.icono;
                            }
                            const hijosIds = new Set((res.item_ids || []).map(String));
                            state.items.forEach(it => {
                                if (it.folder_id === itemId || hijosIds.has(it.id)) {
                                    it.en_papelera = false;
                                    it.folder_id = itemId;
                                }
                            });
                            if (Array.isArray(res.items)) {
                                res.items.forEach(meta => {
                                    const existente = buscarItem(meta.id);
                                    if (!existente) {
                                        state.items.unshift(normalizarItem(Object.assign({}, meta, { folder_id: itemId, en_papelera: false })));
                                    }
                                });
                            }
                        } else {
                            const targetFolder = res.folder_id ? String(res.folder_id) : '0';
                            const it = buscarItem(itemId);
                            if (it) {
                                it.en_papelera = false;
                                it.folder_id = targetFolder;
                            } else {
                                state.items.unshift(normalizarItem(Object.assign({ id: itemId }, res, { folder_id: targetFolder, en_papelera: false })));
                            }
                        }
                    } else {
                        const finalFolder = res.folder_id ? String(res.folder_id) : String(dest);
                        const it = buscarItem(itemId);
                        if (it) {
                            it.en_papelera = false;
                            it.folder_id = finalFolder;
                        }
                    }

                    render();
                    avisarSeguro('Acción completada', 'success');
                })
                .fail(function () {
                    if ($el && $el.length) $el.css('opacity', '1');
                    avisarSeguro('Error de conexión al mover elemento', 'danger');
                })
                .always(function () {
                    state.movimientosEnCurso.delete(lockKey);
                });
        }

        function abrirModalNuevaCarpeta() {
            state.editandoCarpetaId = null;
            state.reabrirGestorAlCerrarForm = state.modalAbierto;
            const $m = $('#modalNuevaCarpeta');
            $m.find('.modal-title').html('<i class="fas fa-folder-plus mr-2"></i>Nueva Carpeta');
            $m.find('.btn-primary').html('<i class="fas fa-check mr-1"></i> Crear Carpeta');
            $('#nombreCarpeta').val('');
            $m.find('.icon-option').removeClass('selected');
            $m.find('.icon-option[data-val="fa-folder"]').addClass('selected');
            if (modo === 'mobile' && state.modalAbierto) {
                $('#modalGestor').modal('hide');
            }
            $m.modal('show');
            setTimeout(() => $('#nombreCarpeta').trigger('focus'), 200);
        }

        function abrirModalEditarCarpeta(e, id) {
            if (e) {
                e.preventDefault();
                e.stopPropagation();
            }
            const c = buscarCarpeta(id);
            if (!c) return;
            state.editandoCarpetaId = c.id;
            state.reabrirGestorAlCerrarForm = state.modalAbierto;
            const $m = $('#modalNuevaCarpeta');
            $m.find('.modal-title').html('<i class="fas fa-edit mr-2"></i>Editar Carpeta');
            $m.find('.btn-primary').html('<i class="fas fa-save mr-1"></i> Guardar Cambios');
            $('#nombreCarpeta').val(c.nombre);
            $m.find('.icon-option').removeClass('selected');
            const $opt = $m.find(`.icon-option[data-val="${c.icono}"]`);
            if ($opt.length) {
                $opt.addClass('selected');
                if ($opt[0].scrollIntoView) {
                    try { $opt[0].scrollIntoView({ block: 'nearest' }); } catch (err) {}
                }
            } else {
                $m.find('.icon-option[data-val="fa-folder"]').addClass('selected');
            }
            if (modo === 'mobile' && state.modalAbierto) {
                $('#modalGestor').modal('hide');
            }
            $m.modal('show');
            setTimeout(() => $('#nombreCarpeta').trigger('focus').select(), 200);
        }

        function guardarCarpetaAjax() {
            const nombre = ($('#nombreCarpeta').val() || '').trim();
            if (!nombre) {
                avisarSeguro('Ingresa un nombre para la carpeta', 'warning');
                $('#nombreCarpeta').trigger('focus');
                return;
            }
            const icono = $('#modalNuevaCarpeta .icon-option.selected').attr('data-val') || 'fa-folder';
            const esEdicion = Boolean(state.editandoCarpetaId);
            const endpoint = esEdicion ? urls.editar : urls.crear;
            const payload = {
                nombre: nombre,
                icono: icono,
                icon: icono,
                csrfmiddlewaretoken: window.CSRF_TOKEN,
            };
            if (esEdicion) payload.carpeta_id = state.editandoCarpetaId;

            $.post(endpoint, payload)
                .done(function (r) {
                    if (!r || r.status !== 'ok') {
                        avisarSeguro((r && r.msg) || 'No se pudo guardar la carpeta', 'danger');
                        return;
                    }
                    if (r.version) state.version = String(r.version);
                    const cData = normalizarCarpeta(r.carpeta || { id: r.id, nombre: r.nombre, icono: r.icono || icono, en_papelera: false });

                    if (esEdicion) {
                        const existente = buscarCarpeta(cData.id);
                        if (existente) {
                            existente.nombre = cData.nombre;
                            existente.icono = cData.icono;
                        }
                    } else if (!buscarCarpeta(cData.id)) {
                        if (tipoItem === 'planilla') state.carpetas.unshift(cData);
                        else {
                            state.carpetas.push(cData);
                            state.carpetas.sort((a, b) => a.nombre.localeCompare(b.nombre));
                        }
                    }

                    state.editandoCarpetaId = null;
                    $('#nombreCarpeta').val('');
                    $('#modalNuevaCarpeta').modal('hide');
                    render();
                    avisarSeguro(esEdicion ? 'Carpeta actualizada' : 'Carpeta creada correctamente', 'success');
                })
                .fail(function (xhr) {
                    const msg = (xhr.responseJSON && xhr.responseJSON.msg) || 'Error de conexión al guardar carpeta';
                    avisarSeguro(msg, 'danger');
                });
        }

        function vaciarPapelera() {
            const plural = etiquetas.itemPlural || 'elementos';
            confirmarSeguro(`¿Estás seguro de vaciar toda la papelera de ${plural}? Esta acción no se puede deshacer.`, {
                titulo: 'Vaciar Papelera',
                textoConfirmar: 'Vaciar papelera',
            }).then(function (ok) {
                if (!ok) return;
                $.post(urls.mover, {
                    destino: 'vaciar',
                    csrfmiddlewaretoken: window.CSRF_TOKEN,
                })
                    .done(function (r) {
                        if (!r || r.status !== 'ok') {
                            avisarSeguro((r && r.msg) || 'No se pudo vaciar la papelera', 'danger');
                            return;
                        }
                        if (r.version) state.version = String(r.version);
                        state.items = state.items.filter(it => !it.en_papelera);
                        state.carpetas = state.carpetas.filter(c => !c.en_papelera);
                        render();
                        avisarSeguro('Papelera vaciada correctamente', 'success');
                    })
                    .fail(function () {
                        avisarSeguro('Error de conexión al vaciar papelera', 'danger');
                    });
            });
        }

        function eliminarDefinitivo(e, tipo, id) {
            if (e) {
                e.preventDefault();
                e.stopPropagation();
            }
            const singular = etiquetas.itemSingular || 'elemento';
            const msg = tipo === 'carpeta'
                ? '¿Deseas eliminar definitivamente esta carpeta y sus elementos en papelera? Esta acción no se puede deshacer.'
                : `¿Deseas eliminar definitivamente este ${singular}? Esta acción no se puede deshacer.`;
            confirmarSeguro(msg, {
                titulo: 'Eliminar definitivamente',
                textoConfirmar: 'Sí, eliminar',
            }).then(function (ok) {
                if (!ok) return;
                $.post(urls.mover, {
                    tipo: tipo,
                    item_id: id,
                    destino: 'eliminar_definitivo',
                    csrfmiddlewaretoken: window.CSRF_TOKEN,
                })
                    .done(function (r) {
                        if (!r || r.status !== 'ok') {
                            avisarSeguro((r && r.msg) || 'No se pudo eliminar el elemento', 'danger');
                            return;
                        }
                        if (r.version) state.version = String(r.version);
                        const sid = String(id);
                        if (tipo === 'carpeta') {
                            const borrados = new Set((r.deleted_item_ids || []).map(String));
                            state.carpetas = state.carpetas.filter(c => c.id !== sid);
                            state.items = state.items.filter(it => !borrados.has(it.id) && !(it.en_papelera && it.folder_id === sid));
                            state.items.forEach(it => {
                                if (it.folder_id === sid) it.folder_id = '0';
                            });
                        } else {
                            state.items = state.items.filter(it => it.id !== sid);
                        }
                        verificarVisorAbierto();
                        render();
                        avisarSeguro('Elemento eliminado definitivamente', 'warning');
                    })
                    .fail(function () {
                        avisarSeguro('Error de conexión al eliminar elemento', 'danger');
                    });
            });
        }

        function eliminarCarpetaRapido(e, id) {
            if (e) {
                e.preventDefault();
                e.stopPropagation();
            }
            const plural = etiquetas.itemPlural || 'elementos';
            confirmarSeguro(`¿Mover esta carpeta y sus ${plural} a la papelera?`, {
                titulo: 'Mover a Papelera',
                textoConfirmar: 'Mover a papelera',
            }).then(function (ok) {
                if (!ok) return;
                moverElemento('carpeta', id, 'papelera', $(`#drop_folder_${id}`));
            });
        }

        function restaurarItemDirecto(e, tipo, id) {
            if (e) {
                e.preventDefault();
                e.stopPropagation();
            }
            const $el = tipo === 'carpeta' ? $(`#drag_folder_trash_${id}`) : $(`#drag_doc_${id}, #modal_item_p_${id}`);
            moverElemento(tipo, id, 'restaurar', $el);
        }

        function sincronizarEstado(silencioso) {
            if (!urls.estado || state.sincronizando) return;
            state.sincronizando = true;
            state.ultimoSyncTs = Date.now();

            $.get(urls.estado, { v: state.version })
                .done(function (res) {
                    if (!res || res.status !== 'ok') return;
                    if (res.changed) {
                        state.version = String(res.version || '');
                        state.carpetas = (res.carpetas || []).map(normalizarCarpeta);
                        state.items = (res.items || []).map(normalizarItem);
                        verificarVisorAbierto();
                        render();
                        if (!silencioso) {
                            avisarSeguro('Cambios sincronizados', 'info');
                        }
                    } else if (!silencioso) {
                        avisarSeguro('Todo está actualizado', 'success');
                    }
                })
                .always(function () {
                    state.sincronizando = false;
                });
        }

        function inicializarEventos() {

            $(document).off('click.gestorIcon', '#modalNuevaCarpeta .icon-option')
                .on('click.gestorIcon', '#modalNuevaCarpeta .icon-option', function () {
                    $('#modalNuevaCarpeta .icon-option').removeClass('selected');
                    $(this).addClass('selected');
                });

            $(document).off('keydown.gestorNombre', '#nombreCarpeta')
                .on('keydown.gestorNombre', '#nombreCarpeta', function (e) {
                    if (e.key === 'Enter') {
                        e.preventDefault();
                        guardarCarpetaAjax();
                    }
                });

            $(document).off('click.gestorFondo', `${selectores.carruselCarpetas || '#mainFolderCarousel'} .btn-folder`)
                .on('click.gestorFondo', `${selectores.carruselCarpetas || '#mainFolderCarousel'} .btn-folder`, function () {
                    filtrarFondo($(this).attr('data-id'));
                });

            $(document).off('click.gestorModalFolder', '#modalGestor .draggable-folder')
                .on('click.gestorModalFolder', '#modalGestor .draggable-folder', function (e) {
                    if (Date.now() < touchDrag.bloquearClickHasta) return;
                    if ($(e.target).closest('.btn-edit-folder, .btn-delete-folder').length) return;
                    verContenidoCarpeta($(this).attr('data-id'));
                });

            $(document).off('click.gestorEditFolder', '#modalGestor .btn-edit-folder')
                .on('click.gestorEditFolder', '#modalGestor .btn-edit-folder', function (e) {
                    abrirModalEditarCarpeta(e, $(this).attr('data-id'));
                });

            $(document).off('click.gestorDelFolder', '#modalGestor .btn-delete-folder')
                .on('click.gestorDelFolder', '#modalGestor .btn-delete-folder', function (e) {
                    eliminarCarpetaRapido(e, $(this).attr('data-id'));
                });

            $(document).off('click.gestorRestore', '#poolVisualizador .btn-quick-restore')
                .on('click.gestorRestore', '#poolVisualizador .btn-quick-restore', function (e) {
                    restaurarItemDirecto(e, $(this).attr('data-type'), $(this).attr('data-id'));
                });

            $(document).off('click.gestorPermDel', '#poolVisualizador .btn-delete-permanent')
                .on('click.gestorPermDel', '#poolVisualizador .btn-delete-permanent', function (e) {
                    eliminarDefinitivo(e, $(this).attr('data-type'), $(this).attr('data-id'));
                });

            $('#modalGestor .new-folder-zone, #modalGestor .btn-new-folder-modal, #modalGestor .btn-nueva-action')
                .removeAttr('onclick')
                .off('click.gestorNueva')
                .on('click.gestorNueva', function () {
                    abrirModalNuevaCarpeta();
                });

            $('#modalNuevaCarpeta').off('hidden.bs.modal.gestor').on('hidden.bs.modal.gestor', function () {
                state.editandoCarpetaId = null;
                if (modo === 'mobile' && state.reabrirGestorAlCerrarForm) {
                    state.reabrirGestorAlCerrarForm = false;
                    $('#modalGestor').modal('show');
                }
            });

            $('#modalGestor').off('shown.bs.modal.gestor hidden.bs.modal.gestor')
                .on('shown.bs.modal.gestor', function () {
                    state.modalAbierto = true;
                    if (modo === 'mobile') {
                        document.body.classList.add('asic-gestor-mobile-open');
                        bloquearRecargaNativa(false);
                        vincularEventosTactilesModal(true);
                    }
                    render();
                    sincronizarEstado(true);
                })
                .on('hidden.bs.modal.gestor', function () {
                    state.modalAbierto = false;
                    if (modo === 'mobile') {
                        vincularEventosTactilesModal(false);
                        document.body.classList.remove('asic-gestor-mobile-open');
                        bloquearRecargaNativa(true);
                    }
                    destruirDragAndDrop();
                });

            $(document).off('visibilitychange.gestor').on('visibilitychange.gestor', function () {
                if (document.visibilityState === 'visible' && (Date.now() - state.ultimoSyncTs) > 15000) {
                    sincronizarEstado(true);
                }
            });

            if (selectores.buscador) {
                let timerBusq = null;
                $(document).off('input.gestorBusq', selectores.buscador)
                    .on('input.gestorBusq', selectores.buscador, function () {
                        const val = this.value;
                        clearTimeout(timerBusq);
                        timerBusq = setTimeout(() => filtrarTexto(val), 150);
                    });
            }
        }

        inicializarEventos();
        render();

        return {
            state,
            render,
            filtrarFondo,
            filtrarTexto,
            verContenidoCarpeta,
            verPapelera,
            abrirModalNuevaCarpeta,
            abrirModalEditarCarpeta,
            guardarCarpetaAjax,
            vaciarPapelera,
            eliminarDefinitivo,
            eliminarCarpetaRapido,
            restaurarItemDirecto,
            sincronizarEstado,
            abrirGestor: function () {
                $('#modalGestor').modal('show');
            },
        };
    };
})(window, jQuery);

$(document).ready(function() {
    console.log('Reducer Guard v1.0 iniciado');

    const guardarAvisos = (avisos) => {
        avisos.forEach(a => window.avisar && window.avisar(a.texto, a.tipo));
    };

    const $overlay = $('#escudo-overlay');
    const $bar = $('#escudo-bar');
    const $status = $('#escudo-status');
    const $percent = $('#escudo-percent');
    const $fileInfo = $('#file-info');
    const $cancelBtn = $('#escudo-cancel');

    if (!$overlay.length) {
        console.warn('Overlay no encontrado');
        return;
    }

    let currentXHR = null;

    const getCsrfToken = () => {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    };

    const FORMATOS_PERMITIDOS_IMAGEN = [
        'png', 'jpg', 'jpeg', 'webp', 'avif', 'gif', 'svg', 'bmp', 'ico', 'tif', 'tiff', 'heic', 'heif'
    ];
    const FORMATOS_PERMITIDOS_DOCUMENTO = [
        'pdf', 'doc', 'docx', 'txt', 'rtf', 'odt',
        'xls', 'xlsx', 'csv', 'ods',
        'ppt', 'pptx', 'odp', 'json'
    ];
    const FORMATOS_MEDICOS = [
        'dcm', 'dicom', 'nii', 'nifti', 'mha', 'mhd', 'nrrd'
    ];
    const FORMATOS_BLOQUEADOS = [
        'mp4', 'mkv', 'avi', 'mov', 'flv', 'wmv', 'webm', 'm4v',
        'mp3', 'wav', 'ogg', 'flac', 'm4a', 'aac',
        'zip', 'rar', '7z', 'tar', 'gz', 'bz2', 'xz'
    ];

    const extensionToType = new Map([
        ...FORMATOS_PERMITIDOS_IMAGEN.map(ext => [ext, 'IMAGEN']),
        ...FORMATOS_PERMITIDOS_DOCUMENTO.map(ext => [ext, 'DOCUMENTO']),
        ...FORMATOS_MEDICOS.map(ext => [ext, 'MEDICO']),
        ...FORMATOS_BLOQUEADOS.map(ext => [ext, 'BLOQUEADO'])
    ]);

    const obtenerTipoArchivo = (ext) => extensionToType.get(ext) || 'DESCONOCIDO';

    const formatearPeso = (mb) => {
        if (mb >= 1024) return `${(mb / 1024).toFixed(2)} GB (${mb.toFixed(2)} MB)`;
        return `${mb.toFixed(2)} MB`;
    };

    const generarDesglose = (files) => {
        const categorias = {};
        let totalMB = 0;
        for (let file of files) {
            const ext = file.name.split('.').pop().toLowerCase();
            const tipo = obtenerTipoArchivo(ext);
            const sizeMB = file.size / (1024 * 1024);
            if (!categorias[tipo]) categorias[tipo] = { count: 0, totalMB: 0 };
            categorias[tipo].count++;
            categorias[tipo].totalMB += sizeMB;
            totalMB += sizeMB;
        }
        return { categorias, totalMB };
    };

    const construirHTMLDesglose = (categorias, totalMB, limite) => {
        let html = '<div class="file-breakdown">';
        const sorted = Object.entries(categorias).sort((a, b) => a[0].localeCompare(b[0]));
        for (let [tipo, datos] of sorted) {
            html += `
                <div class="file-breakdown-item">
                    <span class="type">${tipo}</span>
                    <span>
                        <span class="count">${datos.count} archivo(s)</span>
                        <span class="size">${datos.totalMB.toFixed(2)} MB</span>
                    </span>
                </div>
            `;
        }
        html += `
            <div class="total-highlight">
                <span>TOTAL</span>
                <span>${totalMB.toFixed(2)} MB / ${limite} MB</span>
            </div>
        `;
        html += '</div>';
        return html;
    };

    const mostrarAlertaSegura = (titulo, mensajeHtml, icono = 'error') => {
        if (typeof Swal !== 'undefined') {
            return Swal.fire({
                title: titulo,
                html: mensajeHtml,
                icon: icono,
                confirmButtonText: 'Entendido'
            });
        }
        const textoPlano = $('<div>').html(mensajeHtml).text().trim();
        if (typeof window.mostrarAviso === 'function') {
            window.mostrarAviso(textoPlano, icono === 'warning' ? 'warning' : 'error', titulo);
        } else {
            alert(titulo + '\n\n' + textoPlano);
        }
        return Promise.resolve({ isConfirmed: true });
    };

    const lanzaErrorDetallado = (titulo, mensajeBase, files, limite) => {
        const { categorias, totalMB } = generarDesglose(files);
        const desgloseHTML = construirHTMLDesglose(categorias, totalMB, limite);
        return mostrarAlertaSegura(titulo, `<p>${mensajeBase}</p>${desgloseHTML}`, 'error');
    };

    const lanzaAdvertenciaDetallada = (titulo, mensajeBase, files, limite, color, callback) => {
        const { categorias, totalMB } = generarDesglose(files);
        const desgloseHTML = construirHTMLDesglose(categorias, totalMB, limite);
        if (typeof Swal !== 'undefined') {
            Swal.fire({
                title: titulo,
                html: `<p>${mensajeBase}</p>${desgloseHTML}`,
                icon: 'warning',
                showCancelButton: true,
                confirmButtonText: 'Sí, continuar',
                cancelButtonText: 'Cancelar',
                confirmButtonColor: color || '#d97706',
                cancelButtonColor: '#64748b'
            }).then((result) => callback(result.isConfirmed));
        } else {
            const textoPlano = $('<div>').html(mensajeBase).text().trim();
            callback(window.confirm(`${titulo}\n\n${textoPlano}`));
        }
    };

    const escaparHtml = (texto) => {
        const caja = document.createElement('div');
        caja.textContent = texto;
        return caja.innerHTML;
    };

    const leerRespuesta = (html) => {
        const doc = new DOMParser().parseFromString(html, 'text/html');
        const avisos = [...doc.querySelectorAll('.custom-toast')].map(el => ({
            tipo: (el.className.match(/custom-toast-(\w+)/) || [])[1] || 'info',
            texto: (el.querySelector('.toast-text') || el).textContent.trim()
        }));
        const hayExito = avisos.some(a => a.tipo === 'success');
        const errores = avisos.filter(a => a.tipo === 'error').map(a => a.texto);
        if (!hayExito) {
            doc.querySelectorAll('.messages .alert-danger, .messages .alert-error, .errorlist li, .alert-error, .alert-danger').forEach(el => {
                if (el.closest('.modal') || el.classList.contains('d-none')) return;
                const estilo = (el.getAttribute('style') || '').toLowerCase();
                if (estilo.includes('display: none') || estilo.includes('display:none')) return;
                const texto = el.textContent.trim();
                if (texto && !errores.includes(texto)) errores.push(texto);
            });
        }
        return { avisos, errores, hayExito };
    };

    const resetFileInput = ($input) => {
        $input.wrap('<form>').closest('form').get(0).reset();
        $input.unwrap();

        $input[0].dispatchEvent(new Event('change', { bubbles: true }));
    };

    const REGLAS_NOTICIA = {
        imagenes: { formatos: ['jpg', 'jpeg', 'png', 'webp'], texto: 'JPG, PNG o WEBP' },
        archivos: { formatos: ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'txt'], texto: 'PDF, Word, Excel o TXT', maximoMB: 15 }
    };

    const validarArchivosIndividuales = (files, formId, nombreCampo) => {
        const errores = [];
        for (let file of files) {
            const ext = file.name.split('.').pop().toLowerCase();
            const tipo = obtenerTipoArchivo(ext);
            const sizeMB = file.size / (1024 * 1024);

            if (formId === 'formImportarDocumento' && ext === 'txt' && file.size > 200 * 1024) {
                errores.push(`«${file.name}» supera el límite del editor editable (200.000 caracteres). Guárdalo como PDF e impórtalo en formato PDF sellado (hasta 25 MB).`);
                continue;
            }

            const reglaNoticia = formId === 'postForm' ? REGLAS_NOTICIA[nombreCampo] : null;
            if (reglaNoticia) {
                if (!reglaNoticia.formatos.includes(ext)) {
                    errores.push({ file, msg: `"${file.name}": en las noticias solo se admite ${reglaNoticia.texto}.` });
                } else if (reglaNoticia.maximoMB && sizeMB > reglaNoticia.maximoMB) {
                    errores.push({ file, msg: `"${file.name}" supera el límite de ${reglaNoticia.maximoMB} MB (${sizeMB.toFixed(2)} MB).` });
                }
                continue;
            }

            if (FORMATOS_BLOQUEADOS.includes(ext)) {
                errores.push({ file, msg: `Formato bloqueado por seguridad: .${ext}` });
                continue;
            }

            if (tipo === 'DESCONOCIDO') {
                errores.push({ file, msg: `Formato no reconocido: .${ext}` });
                continue;
            }

            if (formId === 'uploadJSONForm') {
                if (ext !== 'json') errores.push({ file, msg: `Solo se permiten archivos JSON.` });
                else if (sizeMB > 5) errores.push({ file, msg: `El JSON no puede exceder 5 MB (${sizeMB.toFixed(2)} MB).` });
            }
            else if (formId === 'configForm' && window.location.pathname.includes('configuracion_plantel')) {
                if (tipo === 'IMAGEN' && sizeMB > 10)
                    errores.push({ file, msg: `Las imagenes no pueden superar 10 MB (${sizeMB.toFixed(2)} MB).` });
            }
            else if (formId === 'formImportarDocumento') {
                if (!['pdf', 'docx', 'txt', 'png', 'jpg', 'jpeg', 'webp'].includes(ext)) {
                    errores.push({ file, msg: `"${file.name}": solo se admiten PDF, DOCX, TXT o imágenes (PNG, JPG, WEBP).` });
                } else if (sizeMB > 25) {
                    errores.push({ file, msg: `"${file.name}" supera el límite de 25 MB (${sizeMB.toFixed(2)} MB).` });
                }
            }
            else if (['form-fondo-pc', 'form-fondo-movil', 'form-fondo-portada'].includes(formId)) {
                if (!['jpg', 'jpeg', 'png', 'webp', 'avif'].includes(ext)) {
                    errores.push({ file, msg: `"${file.name}": los fondos solo admiten JPG, PNG, WEBP o AVIF.` });
                } else if (sizeMB > 15) {
                    errores.push({ file, msg: `"${file.name}" supera el límite de 15 MB (${sizeMB.toFixed(2)} MB).` });
                }
            }
        }
        return errores;
    };

    $(document).on('change', 'input[type="file"]', function(e) {
        const files = e.target.files;
        if (!files.length) return;

        const $form = $(this).closest('form');
        const formId = $form.attr('id');
        console.log(`Archivos seleccionados en formulario: ${formId}`);

        const formsMonitoreados = [
            'postForm', 'expedientes-formset', 'mainCommentForm', 'hospital-form', 'form-app',
            'formImportarDocumento', 'uploadJSONForm', 'formIA', 'formCorreo',
            'form-fondo-pc', 'form-fondo-movil', 'form-fondo-portada'
        ];
        if (!formsMonitoreados.includes(formId)) return;

        if (window.location.pathname.includes('respaldos/local') || window.location.pathname.includes('backup-restore')) {
            $fileInfo.text(`Archivo: ${files[0].name}`);
            return;
        }

        const erroresIndividuales = validarArchivosIndividuales(files, formId, this.name);
        if (erroresIndividuales.length > 0) {
            const mensajes = erroresIndividuales.map(e => escaparHtml(e.msg)).join('<br>');
            mostrarAlertaSegura('Archivo(s) no permitido(s)', `<div>${mensajes}</div>`, 'error');
            resetFileInput($(this));
            $fileInfo.text('');
            return;
        }

        const { categorias, totalMB } = generarDesglose(files);
        const tieneMedico = Object.keys(categorias).includes('MEDICO');
        const esExpediente = (formId === 'expedientes-formset');

        let limiteTotal = 500;
        if (esExpediente) {
            limiteTotal = tieneMedico ? 1536 : 512;
        }

        console.log(`Total: ${totalMB.toFixed(2)} MB, medico: ${tieneMedico}, limite: ${limiteTotal} MB`);

        if (totalMB > limiteTotal) {
            lanzaErrorDetallado(
                'LIMITE EXCEDIDO',
                `El conjunto de archivos pesa ${totalMB.toFixed(0)} MB (limite ${limiteTotal} MB).`,
                files,
                limiteTotal,
                '#ff0055'
            );
            resetFileInput($(this));
            $fileInfo.text('');
            return;
        }

        if (esExpediente && tieneMedico && totalMB > 512) {
            lanzaAdvertenciaDetallada(
                'ARCHIVO MEDICO PESADO',
                `Este estudio pesa ${totalMB.toFixed(0)} MB. La subida puede tardar varios minutos.<br><strong>No cierre el navegador ni suspenda el equipo.</strong>`,
                files,
                limiteTotal,
                '#ffaa00',
                (continuar) => {
                    if (continuar) {
                        $fileInfo.text(`${files.length} archivo(s) medico(s) | ${formatearPeso(totalMB)}`);
                    } else {
                        resetFileInput($(this));
                        $fileInfo.text('');
                    }
                }
            );
        } else {
            $fileInfo.text(`${files.length} archivo(s) | ${formatearPeso(totalMB)}`);
        }
    });

    $cancelBtn.on('click', function() {
        if (currentXHR) {
            currentXHR.abort();
            currentXHR = null;
            $status.text('Envío cancelado');
            setTimeout(() => {
                $overlay.hide();
                $status.text('');
            }, 1500);
        }
    });

    const formsProtegidos = [
        '#postForm',
        '#expedientes-formset',
        '#mainCommentForm',
        '#hospital-form',
        '#form-app',
        '#formImportarDocumento',
        '#uploadJSONForm',
        '#configForm',
        '#form-fondo-pc',
        '#form-fondo-movil',
        '#form-fondo-portada'
    ].join(',');

    $(document).on('submit', formsProtegidos, function(e) {
        const $form = $(this);
        const formId = $form.attr('id');
        console.log(`Formulario interceptado: ${formId}`);

        if ($form.attr('enctype') !== 'multipart/form-data') return;

        let hasFiles = false;
        const allFiles = [];
        $form.find('input[type="file"]').each(function() {
            if (this.files.length > 0) {
                hasFiles = true;
                allFiles.push(...Array.from(this.files));
            }
        });
        if (!hasFiles) {
            console.log('Formulario sin archivos, envio normal');
            return;
        }

        e.preventDefault();
        console.log('Envio normal prevenido, usando AJAX');

        const { categorias, totalMB } = generarDesglose(allFiles);
        const tieneMedico = Object.keys(categorias).includes('MEDICO');
        const esExpediente = (formId === 'expedientes-formset');

        let limiteTotal = 500;
        if (esExpediente) {
            limiteTotal = tieneMedico ? 1536 : 512;
        }

        if (totalMB > limiteTotal) {
            lanzaErrorDetallado(
                'LIMITE EXCEDIDO',
                `El conjunto pesa ${totalMB.toFixed(0)} MB (limite ${limiteTotal} MB).`,
                allFiles,
                limiteTotal,
                '#ff0055'
            );
            $form.find('input[type="file"]').each(function() { resetFileInput($(this)); });
            return;
        }

        if (esExpediente && tieneMedico && totalMB > 512) {
            lanzaAdvertenciaDetallada(
                'CONFIRMACION DE SUBIDA PESADA',
                `Se enviaran ${totalMB.toFixed(0)} MB de datos medicos. Esto puede tardar varios minutos.`,
                allFiles,
                limiteTotal,
                '#ffaa00',
                (confirmado) => {
                    if (confirmado) {
                        enviarFormulario($form, allFiles);
                    }
                }
            );
        } else {
            enviarFormulario($form, allFiles);
        }
    });

    function obtenerOrientacion(file) {
        return new Promise((resolve) => {
            const reader = new FileReader();
            reader.onload = function(e) {
                const view = new DataView(e.target.result);
                if (view.getUint16(0, false) !== 0xFFD8) return resolve(1);
                let offset = 2;
                while (offset < view.byteLength) {
                    const marker = view.getUint16(offset, false);
                    offset += 2;
                    if (marker === 0xFFE1) {
                        const exifStart = offset + 2;
                        if (view.getUint32(offset, false) !== 0x45786966) return resolve(1);
                        const little = view.getUint16(offset + 8, false) === 0x4949;
                        offset += 10;
                        const ifd0Offset = view.getUint32(offset, little);
                        offset += ifd0Offset - 8;
                        const tagCount = view.getUint16(offset, little);
                        offset += 2;
                        for (let i = 0; i < tagCount; i++) {
                            const tag = view.getUint16(offset, little);
                            if (tag === 0x0112) {
                                const orientation = view.getUint16(offset + 8, little);
                                return resolve(orientation);
                            }
                            offset += 12;
                        }
                    } else if ((marker & 0xFF00) === 0xFF00) {
                        offset += view.getUint16(offset, false);
                    } else {
                        break;
                    }
                }
                resolve(1);
            };
            reader.readAsArrayBuffer(file.slice(0, 64 * 1024));
        });
    }

    function exportarBlobCanvas(canvas, preferirModerno) {
        const intentar = (mime, calidad) => new Promise((res) => {
            try {
                canvas.toBlob((b) => res(b && b.type === mime ? b : null), mime, calidad);
            } catch (_) {
                res(null);
            }
        });
        if (preferirModerno) {
            return intentar('image/avif', 0.60).then((bAvif) => {
                if (bAvif) return { blob: bAvif, ext: '.avif', mime: 'image/avif' };
                return intentar('image/webp', 0.80).then((bWebp) => {
                    if (bWebp) return { blob: bWebp, ext: '.webp', mime: 'image/webp' };
                    return intentar('image/jpeg', 0.78).then((bJpg) => (
                        bJpg ? { blob: bJpg, ext: '.jpg', mime: 'image/jpeg' } : null
                    ));
                });
            });
        }
        return intentar('image/jpeg', 0.72).then((bJpg) => (
            bJpg ? { blob: bJpg, ext: '.jpg', mime: 'image/jpeg' } : null
        ));
    }

    async function comprimirImagen(file, opciones = {}) {
        const maxDimension = opciones.maxDimension || 1280;
        const preferirModerno = Boolean(opciones.preferirModerno);
        const orientation = await obtenerOrientacion(file);
        return new Promise((resolve, reject) => {
            const img = new Image();
            const objectUrl = URL.createObjectURL(file);

            img.onload = () => {
                URL.revokeObjectURL(objectUrl);

                let origW = img.width;
                let origH = img.height;

                const rotado = (orientation > 4 && orientation < 9);
                let targetW = rotado ? origH : origW;
                let targetH = rotado ? origW : origH;

                if (targetW > maxDimension || targetH > maxDimension) {
                    if (targetW > targetH) {
                        targetH = Math.round((targetH * maxDimension) / targetW);
                        targetW = maxDimension;
                    } else {
                        targetW = Math.round((targetW * maxDimension) / targetH);
                        targetH = maxDimension;
                    }
                }

                const canvas = document.createElement('canvas');
                canvas.width = targetW;
                canvas.height = targetH;
                const ctx = canvas.getContext('2d');

                ctx.fillStyle = '#FFFFFF';
                ctx.fillRect(0, 0, targetW, targetH);

                ctx.save();
                const drawW = rotado ? targetH : targetW;
                const drawH = rotado ? targetW : targetH;

                switch (orientation) {
                    case 2: ctx.transform(-1, 0, 0, 1, targetW, 0); break;
                    case 3: ctx.transform(-1, 0, 0, -1, targetW, targetH); break;
                    case 4: ctx.transform(1, 0, 0, -1, 0, targetH); break;
                    case 5: ctx.transform(0, 1, 1, 0, 0, 0); break;
                    case 6: ctx.transform(0, 1, -1, 0, targetW, 0); break;
                    case 7: ctx.transform(0, -1, -1, 0, targetW, targetH); break;
                    case 8: ctx.transform(0, -1, 1, 0, 0, targetH); break;
                    default: break;
                }

                ctx.drawImage(img, 0, 0, drawW, drawH);
                ctx.restore();

                exportarBlobCanvas(canvas, preferirModerno).then((res) => {
                    if (!res || !res.blob) return reject(new Error('Fallo al comprimir'));
                    const nuevoNombre = file.name.replace(/\.[^/.]+$/, res.ext);
                    resolve(new File([res.blob], nuevoNombre, {
                        type: res.mime,
                        lastModified: Date.now()
                    }));
                }).catch(reject);
            };

            img.onerror = () => {
                URL.revokeObjectURL(objectUrl);
                reject(new Error('Archivo de imagen corrupto'));
            };

            img.src = objectUrl;
        });
    }

    window.ASICResourceGuard = {
        optimizarImagen: async function(file, opciones = {}) {
            if (!file) return file;
            const nombre = file.name || 'imagen.jpg';
            const ext = nombre.includes('.') ? nombre.split('.').pop().toLowerCase() : 'jpg';
            const maxMB = opciones.maxMB || 10;
            if (file.size > maxMB * 1024 * 1024) {
                throw new Error(`La imagen supera el límite máximo de ${maxMB} MB.`);
            }
            if (['gif', 'svg', 'ico'].includes(ext)) {
                return file;
            }
            const umbralBytes = typeof opciones.umbralBytes === 'number' ? opciones.umbralBytes : (250 * 1024);
            if (!opciones.forzar && file.size <= umbralBytes) {
                return file;
            }
            try {
                return await comprimirImagen(file, {
                    maxDimension: opciones.maxDimension || 1280,
                    preferirModerno: Boolean(opciones.preferirModerno)
                });
            } catch (err) {
                console.warn('[ResourceGuard] Fallback a imagen original:', err);
                return file;
            }
        }
    };

    async function enviarFormulario($form, filesArray) {
        console.log('Iniciando proceso de envio...');

        if (typeof tinymce !== 'undefined') tinymce.triggerSave();

        $overlay.css('display', 'flex');
        $bar.css('width', '5%');
        $percent.text('...');

        const formId = $form.attr('id');
        const esFormularioExpediente = (formId === 'expedientes-formset');
        const esFormularioFondo = ['form-fondo-pc', 'form-fondo-movil', 'form-fondo-portada'].includes(formId);

        if (esFormularioExpediente) {
            $status.text('ENVIANDO EXPEDIENTE (SIN COMPRESION)...');
        } else if (esFormularioFondo) {
            $status.text('OPTIMIZANDO FONDO A AVIF/WEBP...');
        } else {
            $status.text('OPTIMIZANDO IMAGENES...');
        }

        const originalFormData = new FormData($form[0]);
        const newFormData = new FormData();

        for (let [key, value] of Array.from(originalFormData.entries())) {
            const extArchivo = (value instanceof File && value.name) ? value.name.split('.').pop().toLowerCase() : '';
            const esImagenComprimible = (
                value instanceof File &&
                (value.type.startsWith('image/') || ['jpg', 'jpeg', 'png', 'webp', 'avif'].includes(extArchivo)) &&
                !['svg', 'gif', 'tif', 'tiff', 'ico'].includes(extArchivo) &&
                !FORMATOS_MEDICOS.includes(extArchivo)
            );
            if (esImagenComprimible) {
                if (esFormularioExpediente) {
                    console.log(`[Expediente] Original sin compresión: ${value.name}`);
                    newFormData.append(key, value, value.name);
                    continue;
                }

                if (extArchivo === 'avif' && value.size <= 250 * 1024) {
                    newFormData.append(key, value, value.name);
                    continue;
                }

                console.log(`[Compresor] Evaluando: ${value.name} (${(value.size/1024/1024).toFixed(2)} MB)`);
                try {
                    const debeComprimir = esFormularioFondo
                        ? (extArchivo !== 'avif' || value.size > 250 * 1024)
                        : (value.size > 250 * 1024);
                    if (debeComprimir) {
                        const opcionesCompresion = esFormularioFondo
                            ? { maxDimension: formId === 'form-fondo-movil' ? 1080 : 1920, preferirModerno: true }
                            : { maxDimension: 1280, preferirModerno: false };
                        const fotoComprimida = await comprimirImagen(value, opcionesCompresion);
                        console.log(`[Compresor] Reducido a: ${(fotoComprimida.size/1024/1024).toFixed(2)} MB (${fotoComprimida.name})`);
                        newFormData.append(key, fotoComprimida, fotoComprimida.name);
                    } else {
                        newFormData.append(key, value, value.name);
                    }
                } catch (e) {
                    console.error(`[Compresor] Error, enviando original`, e);
                    newFormData.append(key, value, value.name);
                }
            } else {
                newFormData.append(key, value);
            }
        }

        const xhr = new XMLHttpRequest();
        currentXHR = xhr;
        const actionUrl = $form.attr('action') || window.location.pathname;

        xhr.upload.addEventListener('progress', function(event) {
            if (event.lengthComputable) {
                const percent = Math.round((event.loaded / event.total) * 100);
                $bar.css('width', percent + '%');
                $percent.text(percent + '%');
                if (percent < 30) $status.text('Subiendo archivos...');
                else if (percent < 80) $status.text('Subiendo archivos...');
                else $status.text('FINALIZANDO...');
            }
        });

        xhr.onload = function() {
            currentXHR = null;
            console.log(`Respuesta: ${xhr.status}`);

            const contentType = (xhr.getResponseHeader('Content-Type') || '').toLowerCase();
            if (contentType.includes('application/json')) {
                let data = null;
                try { data = JSON.parse(xhr.responseText); } catch (_) {}
                if (xhr.status >= 200 && xhr.status < 300 && data && data.status === 'ok') {
                    $status.text('Envío completado');
                    const destino = data.url || window.location.href;
                    setTimeout(() => {
                        if (destino && destino !== window.location.href) window.location.href = destino;
                        else window.location.reload();
                    }, 150);
                } else {
                    const msg = (data && (data.mensaje || data.msg || data.error)) || `Código ${xhr.status}`;
                    mostrarAlertaSegura('No se pudo guardar', `<div>${escaparHtml(msg)}</div>`, 'error');
                    $overlay.hide();
                }
                return;
            }

            if (xhr.status >= 200 && xhr.status < 300) {
                const { avisos, errores, hayExito } = leerRespuesta(xhr.responseText);
                const finalUrl = xhr.responseURL;
                if (finalUrl && finalUrl !== window.location.href) {
                    guardarAvisos(avisos);
                    $status.text('Envío completado');
                    setTimeout(() => window.location.href = finalUrl, 200);
                } else if (!hayExito && errores.length > 0) {
                    mostrarAlertaSegura('No se pudo guardar', `<div>${errores.map(escaparHtml).join('<br>')}</div>`, 'error');
                    $overlay.hide();
                } else {
                    guardarAvisos(avisos);
                    $status.text('Envío completado');
                    setTimeout(() => window.location.reload(), 200);
                }
            } else {
                lanzaErrorDetallado('Error en el servidor', `Código ${xhr.status}`, filesArray, 0);
                $overlay.hide();
            }
        };

        xhr.onerror = function() {
            currentXHR = null;
            lanzaErrorDetallado('Error de red', 'Se interrumpió la conexión Wi-Fi con el servidor. Intente nuevamente.', filesArray, 0);
            $overlay.hide();
        };

        xhr.ontimeout = function() {
            currentXHR = null;
            lanzaErrorDetallado('Tiempo de espera agotado', 'La red Wi-Fi tardó demasiado en responder. Verifique su señal e intente de nuevo.', filesArray, 0);
            $overlay.hide();
        };

        xhr.onabort = function() {
            currentXHR = null;
            $overlay.hide();
        };

        xhr.open('POST', actionUrl, true);

        xhr.timeout = (esFormularioExpediente || formId === 'formImportarDocumento') ? 600000 : 120000;
        if (formId === 'formImportarDocumento') {
            xhr.setRequestHeader('X-Requested-With', 'XMLHttpRequest');
        }
        const token = getCsrfToken();
        if (token) xhr.setRequestHeader('X-CSRFToken', token);

        xhr.send(newFormData);
    }
});

(function (window, document) {
    'use strict';

    var zCounter = 10020;
    var esMovilViewport = function () { return window.innerWidth < 768; };

    function copiarAlPortapapeles(texto, btnEl) {
        var val = String(texto || '').trim();
        if (!val || val === 'Resultado...' || val === '...') return;

        function marcarCopiado() {
            if (!btnEl) return;
            var orig = btnEl.dataset.origHtml || btnEl.innerHTML;
            btnEl.dataset.origHtml = orig;
            btnEl.innerHTML = '<i class="fas fa-check mr-1"></i> Copiado';
            btnEl.classList.add('btn-success', 'text-white');
            clearTimeout(btnEl._copyTimer);
            btnEl._copyTimer = setTimeout(function () {
                btnEl.innerHTML = orig;
                btnEl.classList.remove('btn-success', 'text-white');
            }, 1400);
        }

        function fallbackCopy() {
            try {
                var ta = document.createElement('textarea');
                ta.value = val;
                ta.setAttribute('readonly', '');
                ta.style.position = 'fixed';
                ta.style.top = '-9999px';
                ta.style.left = '-9999px';
                document.body.appendChild(ta);
                ta.select();
                ta.setSelectionRange(0, val.length);
                var ok = document.execCommand('copy');
                document.body.removeChild(ta);
                if (ok) marcarCopiado();
            } catch (e) {}
        }

        if (navigator.clipboard && window.isSecureContext) {
            navigator.clipboard.writeText(val).then(marcarCopiado).catch(fallbackCopy);
        } else {
            fallbackCopy();
        }
    }

    function parsearFechaLocal(str) {
        var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(str || '').trim());
        if (!m) return null;
        var dt = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
        return Number.isNaN(dt.getTime()) ? null : dt;
    }

    function formatearNumeroLimpio(num, maxDec) {
        if (!Number.isFinite(num)) return 'Error';
        if (Object.is(num, -0)) num = 0;
        if (Math.abs(num) < 1e-12) return '0';
        var prec = Number(num.toPrecision(12));
        if (Number.isInteger(prec)) return String(prec);
        var decs = maxDec !== undefined ? maxDec : 6;
        return prec.toFixed(decs).replace(/\.?0+$/, '');
    }

    function traerAlFrente(el) {
        if (!el) return;
        zCounter += 1;
        el.style.zIndex = String(zCounter);
    }

    function cerrarSubmenuNotas() {
        var menu = document.getElementById('notes-submenu');
        if (menu) {
            menu.classList.remove('show');
            menu.style.display = 'none';
        }
    }

    function toggleDockBar() {
        var bar = document.getElementById('dock-bar');
        var btn = document.getElementById('master-btn');
        if (!bar || !btn) return;
        var icon = btn.querySelector('i');
        var iconoCerrado = btn.dataset.closedIcon || (icon && icon.classList.contains('fa-plus') ? 'fa-plus' : 'fa-tools');
        btn.dataset.closedIcon = iconoCerrado;

        if (bar.classList.contains('show')) {
            bar.classList.remove('show');
            btn.classList.remove('active');
            cerrarSubmenuNotas();
            if (icon) {
                icon.classList.remove('fa-times');
                icon.classList.add(iconoCerrado);
            }
        } else {
            bar.classList.add('show');
            btn.classList.add('active');
            if (icon) {
                icon.classList.remove(iconoCerrado);
                icon.classList.add('fa-times');
            }
        }
    }

    function toggleTool(id) {
        var el = document.getElementById(id);
        if (!el) return;
        if (el.style.display === 'block') {
            el.style.display = 'none';
            return;
        }

        if (esMovilViewport()) {
            document.querySelectorAll('.tool-window').forEach(function (w) {
                if (w.id !== id) w.style.display = 'none';
            });
            cerrarSubmenuNotas();
        }
        el.style.display = 'block';
        traerAlFrente(el);

        if (!esMovilViewport()) {
            var rect = el.getBoundingClientRect();
            var maxLeft = Math.max(8, window.innerWidth - rect.width - 8);
            var maxTop = Math.max(8, window.innerHeight - 60);
            if (rect.left > maxLeft) el.style.left = maxLeft + 'px';
            if (rect.left < 8) el.style.left = '8px';
            if (rect.top > maxTop) el.style.top = maxTop + 'px';
            if (rect.top < 8) el.style.top = '8px';
        }
    }

    function closeTool(id) {
        var el = document.getElementById(id);
        if (el) el.style.display = 'none';
    }

    function toggleSubMenu() {
        var menu = document.getElementById('notes-submenu');
        if (!menu) return;
        var mostrar = !menu.classList.contains('show');
        menu.classList.toggle('show', mostrar);
        menu.style.display = mostrar ? 'block' : 'none';
        if (mostrar) traerAlFrente(menu);
    }

    function iniciarArrastreVentanas() {
        var isDragging = false;
        var currentDiv = null;
        var offsetX = 0;
        var offsetY = 0;

        document.querySelectorAll('.tool-window').forEach(function (div) {
            div.addEventListener('mousedown', function () { traerAlFrente(div); });
            var header = div.querySelector('.tool-header');
            if (!header) return;
            header.addEventListener('mousedown', function (e) {
                if (esMovilViewport()) return;
                if (e.target && e.target.closest('button')) return;
                isDragging = true;
                currentDiv = div;
                traerAlFrente(div);
                var rect = div.getBoundingClientRect();
                div.style.transform = 'none';
                div.style.right = 'auto';
                div.style.bottom = 'auto';
                div.style.left = rect.left + 'px';
                div.style.top = rect.top + 'px';
                offsetX = e.clientX - rect.left;
                offsetY = e.clientY - rect.top;
            });
        });

        document.addEventListener('mousemove', function (e) {
            if (!isDragging || !currentDiv) return;
            e.preventDefault();
            var rect = currentDiv.getBoundingClientRect();
            var minVis = Math.min(rect.width, 120);
            var nx = e.clientX - offsetX;
            var ny = e.clientY - offsetY;
            nx = Math.max(-rect.width + minVis, Math.min(window.innerWidth - minVis, nx));
            ny = Math.max(0, Math.min(window.innerHeight - 44, ny));
            currentDiv.style.left = nx + 'px';
            currentDiv.style.top = ny + 'px';
        });

        document.addEventListener('mouseup', function () {
            isDragging = false;
            currentDiv = null;
        });
    }

    function claveNota(num) { return 'asic_nota_rapida_' + num; }

    function actualizarIndicadorNota(num, tieneContenido) {
        var btn = document.querySelector('.btn-sub-note[data-note="' + num + '"]');
        if (btn) btn.classList.toggle('has-content', Boolean(tieneContenido));
    }

    function iniciarNotasPersistentes() {
        document.querySelectorAll('.big-note').forEach(function (win) {
            var match = /^note-(\d+)$/.exec(win.id || '');
            if (!match) return;
            var num = match[1];
            var ta = win.querySelector('.note-area');
            if (!ta) return;

            var guardado = '';
            try { guardado = localStorage.getItem(claveNota(num)) || ''; } catch (e) {}
            ta.value = guardado;
            actualizarIndicadorNota(num, Boolean(guardado.trim()));

            var statusEl = win.querySelector('.note-save-status');
            var timer = null;
            ta.addEventListener('input', function () {
                var val = ta.value;
                actualizarIndicadorNota(num, Boolean(val.trim()));
                clearTimeout(timer);
                timer = setTimeout(function () {
                    try { localStorage.setItem(claveNota(num), val); } catch (e) {}
                    if (statusEl) {
                        statusEl.textContent = 'Guardado';
                        statusEl.style.opacity = '1';
                        clearTimeout(statusEl._t);
                        statusEl._t = setTimeout(function () { statusEl.style.opacity = '0.55'; }, 1200);
                    }
                }, 180);
            });
        });
    }

    function limpiarNota(num) {
        var win = document.getElementById('note-' + num);
        if (!win) return;
        var ta = win.querySelector('.note-area');
        if (!ta || !ta.value.trim()) return;
        ta.value = '';
        try { localStorage.removeItem(claveNota(num)); } catch (e) {}
        actualizarIndicadorNota(num, false);
        var statusEl = win.querySelector('.note-save-status');
        if (statusEl) statusEl.textContent = 'Vacía';
    }

    function transformText(action) {
        var el = document.getElementById('text-input');
        if (!el) return;
        if (action === 'clear') {
            el.value = '';
            updateStats();
            return;
        }
        var val = el.value;
        if (!val) return;
        if (action === 'upper') val = val.toUpperCase();
        else if (action === 'lower') val = val.toLowerCase();
        else if (action === 'title') {
            val = val.toLowerCase().replace(/(^|\s)\S/g, function (c) { return c.toUpperCase(); });
        } else if (action === 'clean') val = val.replace(/\s+/g, ' ').trim();
        else if (action === 'no-accents') val = val.normalize('NFD').replace(/[\u0300-\u036f]/g, '');
        else if (action === 'one-line') val = val.replace(/(\r\n|\n|\r)+/g, ' ').replace(/\s+/g, ' ').trim();
        else if (action === 'only-num') val = val.replace(/[^0-9.,]+/g, ' ').trim();
        el.value = val;
        updateStats();
    }

    function updateStats() {
        var el = document.getElementById('text-input');
        var stats = document.getElementById('text-stats');
        if (!el || !stats) return;
        var txt = el.value;
        var chars = txt.length;
        var words = txt.trim() === '' ? 0 : txt.trim().split(/\s+/).length;
        stats.textContent = chars + ' caracteres | ' + words + ' palabras';
    }

    function copyTransformed(btnEl) {
        var el = document.getElementById('text-input');
        if (!el) return;
        copiarAlPortapapeles(el.value, btnEl);
    }

    function calcDiff() {
        var el1 = document.getElementById('d1');
        var el2 = document.getElementById('d2');
        var res = document.getElementById('res-diff');
        if (!el1 || !el2 || !res) return;
        var d1 = parsearFechaLocal(el1.value);
        var d2 = parsearFechaLocal(el2.value);
        if (!d1 || !d2) return;
        var dias = Math.round(Math.abs(d2.getTime() - d1.getTime()) / 86400000);
        var extra = '';
        if (dias >= 30) {
            var meses = (dias / 30.4375).toFixed(1).replace(/\.0$/, '');
            extra = ' (~' + meses + ' meses)';
        } else if (dias >= 7) {
            var sem = Math.floor(dias / 7);
            var resto = dias % 7;
            extra = ' (' + sem + ' sem' + (resto ? ' y ' + resto + ' d' : '') + ')';
        }
        res.textContent = dias + (dias === 1 ? ' día' : ' días') + extra;
        res.style.display = 'block';
    }

    function addDays() {
        var elBase = document.getElementById('d-base');
        var elDays = document.getElementById('d-days');
        var res = document.getElementById('res-add');
        if (!elBase || !elDays || !res) return;
        var base = parsearFechaLocal(elBase.value);
        var days = parseInt(elDays.value, 10);
        if (!base || Number.isNaN(days)) return;
        var destino = new Date(base.getFullYear(), base.getMonth(), base.getDate() + days);
        var diasSemana = ['Dom', 'Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb'];
        var dd = String(destino.getDate()).padStart(2, '0');
        var mm = String(destino.getMonth() + 1).padStart(2, '0');
        var yyyy = destino.getFullYear();
        res.textContent = diasSemana[destino.getDay()] + ' ' + dd + '/' + mm + '/' + yyyy;
        res.style.display = 'block';
    }

    function calcAge() {
        var elBirth = document.getElementById('d-birth');
        var res = document.getElementById('res-age');
        if (!elBirth || !res) return;
        var birth = parsearFechaLocal(elBirth.value);
        if (!birth) return;
        var hoy = new Date();
        var today = new Date(hoy.getFullYear(), hoy.getMonth(), hoy.getDate());
        if (birth > today) {
            res.textContent = 'Fecha futura';
            res.style.display = 'block';
            return;
        }
        var years = today.getFullYear() - birth.getFullYear();
        var months = today.getMonth() - birth.getMonth();
        if (today.getDate() < birth.getDate()) months -= 1;
        if (months < 0) {
            years -= 1;
            months += 12;
        }
        res.textContent = years + (years === 1 ? ' año' : ' años') + (months > 0 ? ', ' + months + (months === 1 ? ' mes' : ' meses') : '');
        res.style.display = 'block';
    }

    function leerTodos() {
        try {
            var arr = JSON.parse(localStorage.getItem('myTodos') || '[]');
            return Array.isArray(arr) ? arr : [];
        } catch (e) {
            return [];
        }
    }

    function guardarTodos(todos) {
        try { localStorage.setItem('myTodos', JSON.stringify(todos)); } catch (e) {}
    }

    function loadTodos() {
        var list = document.getElementById('todo-list');
        if (!list) return;
        list.innerHTML = '';
        var todos = leerTodos();
        if (!todos.length) {
            var empty = document.createElement('li');
            empty.className = 'text-muted small text-center py-2';
            empty.textContent = 'Sin tareas pendientes.';
            list.appendChild(empty);
            return;
        }
        todos.forEach(renderTodo);
    }

    function renderTodo(todo) {
        var list = document.getElementById('todo-list');
        if (!list) return;
        var li = document.createElement('li');
        li.className = 'todo-item ' + (todo.done ? 'done' : '');
        var chk = document.createElement('input');
        chk.type = 'checkbox';
        chk.checked = Boolean(todo.done);
        chk.addEventListener('change', function () { toggleTodo(todo.id); });
        var spanTxt = document.createElement('span');
        spanTxt.textContent = String(todo.text || '');
        var spanRem = document.createElement('button');
        spanRem.type = 'button';
        spanRem.className = 'todo-remove';
        spanRem.title = 'Eliminar tarea';
        spanRem.innerHTML = '&times;';
        spanRem.addEventListener('click', function () { removeTodo(todo.id); });
        li.appendChild(chk);
        li.appendChild(spanTxt);
        li.appendChild(spanRem);
        list.appendChild(li);
    }

    function addTodo() {
        var input = document.getElementById('todo-input');
        if (!input || !input.value.trim()) return;
        var todos = leerTodos();
        todos.push({ id: Date.now(), text: input.value.trim(), done: false });
        guardarTodos(todos);
        input.value = '';
        loadTodos();
    }

    function toggleTodo(id) {
        var todos = leerTodos();
        var t = todos.find(function (x) { return x.id === id; });
        if (t) {
            t.done = !t.done;
            guardarTodos(todos);
            loadTodos();
        }
    }

    function removeTodo(id) {
        guardarTodos(leerTodos().filter(function (x) { return x.id !== id; }));
        loadTodos();
    }

    function clearTodos() {
        guardarTodos(leerTodos().filter(function (x) { return !x.done; }));
        loadTodos();
    }

    function moverReglaY(clientY) {
        var r = document.getElementById('reading-ruler');
        if (r && typeof clientY === 'number') {
            var y = Math.max(0, Math.min(window.innerHeight - 4, clientY + 4));
            r.style.top = y + 'px';
        }
    }

    function onMouseRuler(e) { moverReglaY(e.clientY); }
    function onTouchRuler(e) {
        if (e.touches && e.touches.length > 0) {
            moverReglaY(e.touches[0].clientY);
        }
    }

    function toggleRuler() {
        var r = document.getElementById('reading-ruler');
        var btn = document.getElementById('btn-ruler');
        if (!r || !btn) return;
        if (r.style.display === 'block') {
            r.style.display = 'none';
            document.removeEventListener('mousemove', onMouseRuler);
            document.removeEventListener('touchmove', onTouchRuler);
            document.removeEventListener('touchstart', onTouchRuler);
            btn.classList.remove('active-ruler');
        } else {
            r.style.display = 'block';
            if (!r.style.top) r.style.top = Math.round(window.innerHeight * 0.45) + 'px';
            document.addEventListener('mousemove', onMouseRuler);
            document.addEventListener('touchmove', onTouchRuler, { passive: true });
            document.addEventListener('touchstart', onTouchRuler, { passive: true });
            btn.classList.add('active-ruler');
        }
    }

    var FACTORES_UNIDADES = {
        peso: { mcg: 0.000001, mg: 0.001, g: 1, kg: 1000, lb: 453.592, oz: 28.3495, t: 1000000 },
        volumen: { ml: 1, cc: 1, l: 1000, gotas: 0.05, cdita: 5, cda: 15, oz_fl: 29.57, gal: 3785.41 },
        distancia: { mm: 0.001, cm: 0.01, m: 1, km: 1000, in: 0.0254, ft: 0.3048, yd: 0.9144, mi: 1609.34 },
        presion: { mmhg: 1, kpa: 7.50062, psi: 51.7149, bar: 750.062, atm: 760 },
        temperatura: { c: 1, f: 1, k: 1 },
        glucosa: { mgdl: 1, mmol: 18.0182 },
        datos: { b: 0.000001, kb: 0.001, mb: 1, gb: 1024, tb: 1048576 },
    };

    var ETIQUETAS_UNIDADES = {
        mcg: 'mcg', mg: 'mg', g: 'g', kg: 'kg', lb: 'lb', oz: 'oz', t: 't',
        ml: 'ml', cc: 'cc', l: 'L', gotas: 'gotas', cdita: 'cdita', cda: 'cda', oz_fl: 'oz fl', gal: 'gal',
        mm: 'mm', cm: 'cm', m: 'm', km: 'km', in: 'in', ft: 'ft', yd: 'yd', mi: 'mi',
        mmhg: 'mmHg', kpa: 'kPa', psi: 'PSI', bar: 'bar', atm: 'atm',
        c: '°C', f: '°F', k: 'K',
        mgdl: 'mg/dL', mmol: 'mmol/L',
        b: 'B', kb: 'KB', mb: 'MB', gb: 'GB', tb: 'TB',
    };

    function enteroALetrasES(n) {
        n = Math.floor(Math.abs(n));
        if (n === 0) return 'cero';
        var unidades = ['', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve'];
        var especiales = ['diez', 'once', 'doce', 'trece', 'catorce', 'quince', 'dieciséis', 'diecisiete', 'dieciocho', 'diecinueve'];
        var veintis = ['veinte', 'veintiuno', 'veintidós', 'veintitrés', 'veinticuatro', 'veinticinco', 'veintiséis', 'veintisiete', 'veintiocho', 'veintinueve'];
        var decenas = ['', '', 'veinte', 'treinta', 'cuarenta', 'cincuenta', 'sesenta', 'setenta', 'ochenta', 'noventa'];
        var centenas = ['', 'ciento', 'doscientos', 'trescientos', 'cuatrocientos', 'quinientos', 'seiscientos', 'setecientos', 'ochocientos', 'novecientos'];

        function menor1000(num, apocopar) {
            if (num === 0) return '';
            if (num === 100) return 'cien';
            var partes = [];
            var c = Math.floor(num / 100);
            var r = num % 100;
            if (c > 0) partes.push(centenas[c]);
            if (r >= 10 && r <= 19) {
                partes.push(especiales[r - 10]);
            } else if (r >= 20 && r <= 29) {
                if (r === 21 && apocopar) partes.push('veintiún');
                else partes.push(veintis[r - 20]);
            } else {
                var d = Math.floor(r / 10);
                var u = r % 10;
                var uTxt = (u === 1 && apocopar) ? 'un' : unidades[u];
                if (d > 0 && u > 0) partes.push(decenas[d] + ' y ' + uTxt);
                else if (d > 0) partes.push(decenas[d]);
                else if (u > 0) partes.push(uTxt);
            }
            return partes.join(' ');
        }

        function menorMillon(num, apocopar) {
            var miles = Math.floor(num / 1000);
            var resto = num % 1000;
            var partes = [];
            if (miles === 1) partes.push('mil');
            else if (miles > 1) partes.push(menor1000(miles, true) + ' mil');
            if (resto > 0) partes.push(menor1000(resto, apocopar));
            return partes.join(' ');
        }

        var millones = Math.floor(n / 1000000);
        var restoMill = n % 1000000;
        var salida = [];
        if (millones === 1) salida.push('un millón');
        else if (millones > 1) salida.push(menorMillon(millones, true) + ' millones');
        if (restoMill > 0) salida.push(menorMillon(restoMill, false));
        return salida.join(' ');
    }

    function numeroALetrasES(valorRaw, modoMoneda) {
        var limpio = String(valorRaw || '').trim().replace(',', '.');
        if (!limpio) return { ok: false, texto: 'Esperando valor...' };
        var num = Number(limpio);
        if (!Number.isFinite(num) || Math.abs(num) >= 1e12) {
            return { ok: false, texto: 'Valor fuera de rango' };
        }
        var neg = num < 0;
        var absVal = Math.abs(num);
        var texto = '';

        if (modoMoneda) {
            var ent = Math.floor(absVal);
            var cents = Math.round((absVal - ent) * 100);
            if (cents === 100) { ent += 1; cents = 0; }
            var entTxt = enteroALetrasES(ent).replace(/\buno$/, 'un');
            var moneda = ent === 1 ? 'bolívar' : 'bolívares';
            var centStr = String(cents).padStart(2, '0');
            texto = (neg ? 'menos ' : '') + entTxt + ' ' + moneda + ' con ' + centStr + '/100';
        } else {
            var partes = limpio.replace(/^-/, '').split('.');
            var entero = parseInt(partes[0] || '0', 10);
            var decStr = (partes[1] || '').replace(/0+$/, '');
            texto = (neg ? 'menos ' : '') + enteroALetrasES(entero);
            if (decStr) {
                var decNum = parseInt(decStr.slice(0, 6), 10);
                if (!Number.isNaN(decNum) && decNum > 0) {
                    texto += ' coma ' + enteroALetrasES(decNum);
                }
            }
        }
        texto = texto.charAt(0).toUpperCase() + texto.slice(1);
        return { ok: true, texto: texto };
    }

    function actualizarOpcionesUnidad() {
        var selTipo = document.getElementById('tipo-unidad');
        var selOrig = document.getElementById('unidad-origen');
        var selDest = document.getElementById('unidad-destino');
        if (!selTipo || !selOrig || !selDest) return;
        var factores = FACTORES_UNIDADES[selTipo.value] || FACTORES_UNIDADES.peso;
        var keys = Object.keys(factores);
        selOrig.innerHTML = '';
        selDest.innerHTML = '';
        keys.forEach(function (k) {
            var lbl = ETIQUETAS_UNIDADES[k] || k.toUpperCase();
            selOrig.add(new Option(lbl, k));
            selDest.add(new Option(lbl, k));
        });
        if (keys.length > 1) selDest.selectedIndex = 1;
        convertirUniversal('unidades');
    }

    function invertirUnidades() {
        var selOrig = document.getElementById('unidad-origen');
        var selDest = document.getElementById('unidad-destino');
        if (!selOrig || !selDest) return;
        var tmp = selOrig.value;
        selOrig.value = selDest.value;
        selDest.value = tmp;
        convertirUniversal('unidades');
    }

    function switchTab(id, btn) {
        var win = document.getElementById('tool-convert');
        if (!win) return;
        win.querySelectorAll('.converter-section').forEach(function (sec) {
            sec.classList.remove('active');
            sec.style.display = 'none';
        });
        win.querySelectorAll('.tab-btn').forEach(function (b) { b.classList.remove('active'); });
        var target = document.getElementById(id);
        if (target) {
            target.classList.add('active');
            target.style.display = 'block';
        }
        if (btn) btn.classList.add('active');
        if (id === 'tab-letras') convertirUniversal('letras');
        else if (id === 'tab-unidades') convertirUniversal('unidades');
        else if (id === 'tab-clinica') calcularClinica();
    }

    function pintarResultadoConversor(texto, clase) {
        var r = document.getElementById('resultado-universal');
        if (!r) return;
        r.innerHTML = '';
        var span = document.createElement('span');
        span.className = clase || 'text-muted';
        span.textContent = texto;
        r.appendChild(span);
    }

    function convertirUniversal(modo) {
        if (modo === 'letras') {
            var inpL = document.getElementById('input-letras');
            var chkMoneda = document.getElementById('chk-letras-moneda');
            var val = inpL ? inpL.value : '';
            if (!String(val || '').trim()) {
                pintarResultadoConversor('Esperando valor...', 'text-muted');
                return;
            }
            var resL = numeroALetrasES(val, Boolean(chkMoneda && chkMoneda.checked));
            pintarResultadoConversor(resL.texto, resL.ok ? 'text-primary font-weight-bold' : 'text-danger');
            return;
        }

        if (modo === 'unidades') {
            var inpU = document.getElementById('input-unidades');
            var selTipo = document.getElementById('tipo-unidad');
            var selOrig = document.getElementById('unidad-origen');
            var selDest = document.getElementById('unidad-destino');
            var raw = inpU ? String(inpU.value || '').trim().replace(',', '.') : '';
            if (!raw) {
                pintarResultadoConversor('Esperando valor...', 'text-muted');
                return;
            }
            var v = Number(raw);
            if (!Number.isFinite(v)) {
                pintarResultadoConversor('Número inválido', 'text-danger');
                return;
            }
            var tipo = selTipo ? selTipo.value : 'peso';
            var orig = selOrig ? selOrig.value : '';
            var dest = selDest ? selDest.value : '';
            var out = 0;

            if (tipo === 'temperatura') {
                var c = orig === 'f' ? (v - 32) * 5 / 9 : (orig === 'k' ? v - 273.15 : v);
                out = dest === 'f' ? (c * 9 / 5) + 32 : (dest === 'k' ? c + 273.15 : c);
                pintarResultadoConversor(formatearNumeroLimpio(out, 2) + ' ' + (ETIQUETAS_UNIDADES[dest] || dest.toUpperCase()), 'text-success font-weight-bold');
                return;
            }

            var mapa = FACTORES_UNIDADES[tipo];
            if (!mapa || !mapa[orig] || !mapa[dest]) {
                pintarResultadoConversor('Unidad no reconocida', 'text-danger');
                return;
            }
            out = (v * mapa[orig]) / mapa[dest];
            var decs = Math.abs(out) < 0.01 && out !== 0 ? 6 : 4;
            pintarResultadoConversor(formatearNumeroLimpio(out, decs) + ' ' + (ETIQUETAS_UNIDADES[dest] || dest.toUpperCase()), 'text-success font-weight-bold');
        }
    }

    function calcularClinica() {
        var sub = document.getElementById('clinica-modo');
        var modo = sub ? sub.value : 'imc';
        var boxImc = document.getElementById('clinica-box-imc');
        var boxGoteo = document.getElementById('clinica-box-goteo');
        if (boxImc) boxImc.style.display = modo === 'imc' ? 'block' : 'none';
        if (boxGoteo) boxGoteo.style.display = modo === 'goteo' ? 'block' : 'none';

        if (modo === 'imc') {
            var peso = parseFloat((document.getElementById('clin-peso') || {}).value);
            var talla = parseFloat((document.getElementById('clin-talla') || {}).value);
            if (!Number.isFinite(peso) || !Number.isFinite(talla) || peso <= 0 || talla <= 0) {
                pintarResultadoConversor('Ingresa peso (kg) y talla (cm o m)', 'text-muted');
                return;
            }
            var tallaM = talla > 3 ? talla / 100 : talla;
            var imc = peso / (tallaM * tallaM);
            var cat = 'Obesidad III';
            if (imc < 18.5) cat = 'Bajo peso';
            else if (imc < 25) cat = 'Normal';
            else if (imc < 30) cat = 'Sobrepeso';
            else if (imc < 35) cat = 'Obesidad I';
            else if (imc < 40) cat = 'Obesidad II';
            pintarResultadoConversor('IMC: ' + imc.toFixed(1) + ' kg/m2 (' + cat + ')', 'text-primary font-weight-bold');
            return;
        }

        var vol = parseFloat((document.getElementById('clin-vol') || {}).value);
        var horas = parseFloat((document.getElementById('clin-horas') || {}).value);
        var factor = parseFloat((document.getElementById('clin-equipo') || {}).value) || 20;
        if (!Number.isFinite(vol) || !Number.isFinite(horas) || vol <= 0 || horas <= 0) {
            pintarResultadoConversor('Ingresa volumen (ml) y tiempo (horas)', 'text-muted');
            return;
        }
        var mlHora = vol / horas;
        var gttMin = (vol * factor) / (horas * 60);
        pintarResultadoConversor(
            formatearNumeroLimpio(mlHora, 1) + ' ml/h  |  ' + Math.round(gttMin) + ' gotas/min',
            'text-success font-weight-bold'
        );
    }

    function copiarUniversal(btnEl) {
        var r = document.getElementById('resultado-universal');
        if (!r) return;
        copiarAlPortapapeles(r.textContent, btnEl);
    }

    var calcInput = '';
    var calcModoGrados = true;

    function getCalcDisplay() { return document.getElementById('calc-display'); }

    function actualizarDisplayCalc(txt) {
        var d = getCalcDisplay();
        if (d) d.value = txt !== undefined ? txt : calcInput;
    }

    function toggleCalcAngle() {
        calcModoGrados = !calcModoGrados;
        var btn = document.getElementById('btn-calc-angle');
        if (btn) btn.textContent = calcModoGrados ? 'DEG' : 'RAD';
    }

    function calcAppend(v) {
        if (calcInput === 'Error') calcInput = '';
        calcInput += String(v);
        actualizarDisplayCalc();
    }

    function calcFunc(f) {
        if (calcInput === 'Error') calcInput = '';
        if (f === 'pow') calcInput += '^';
        else if (['sin', 'cos', 'tan', 'log', 'sqrt'].indexOf(f) >= 0) calcInput += f + '(';
        actualizarDisplayCalc();
    }

    function calcOperate(o) {
        if (calcInput === 'Error') calcInput = '';
        if (!calcInput && o !== '-') return;
        if (/[+\-*/^]$/.test(calcInput) && o !== '-') {
            calcInput = calcInput.slice(0, -1) + o;
        } else {
            calcInput += o;
        }
        actualizarDisplayCalc();
    }

    function calcBackspace() {
        if (calcInput === 'Error') calcInput = '';
        else calcInput = calcInput.slice(0, -1);
        actualizarDisplayCalc();
    }

    function calcClear() {
        calcInput = '';
        actualizarDisplayCalc('');
    }

    function evaluarExpresionSegura(expr) {
        var s = String(expr || '')
            .replace(/\s+/g, '')
            .replace(/×/g, '*')
            .replace(/÷/g, '/')
            .replace(/π/g, String(Math.PI));

        s = s
            .replace(/(\d|\))(\()/g, '$1*$2')
            .replace(/(\d|\))(sin|cos|tan|log|sqrt)/g, '$1*$2')
            .replace(/(\))(\d)/g, '$1*$2');

        var pos = 0;
        var toRad = function (x) { return calcModoGrados ? (x * Math.PI) / 180 : x; };
        var funcs = {
            sin: function (x) { return Math.sin(toRad(x)); },
            cos: function (x) { return Math.cos(toRad(x)); },
            tan: function (x) { return Math.tan(toRad(x)); },
            log: Math.log10,
            sqrt: Math.sqrt,
        };

        function parseExpr() {
            var val = parseTerm();
            while (pos < s.length && (s[pos] === '+' || s[pos] === '-')) {
                var op = s[pos++];
                var rhs = parseTerm();
                val = op === '+' ? val + rhs : val - rhs;
            }
            return val;
        }
        function parseTerm() {
            var val = parsePower();
            while (pos < s.length && (s[pos] === '*' || s[pos] === '/')) {
                var op = s[pos++];
                var rhs = parsePower();
                if (op === '/' && rhs === 0) throw new Error('División por cero');
                val = op === '*' ? val * rhs : val / rhs;
            }
            return val;
        }
        function parsePower() {
            var base = parseUnary();
            if (pos < s.length && s[pos] === '^') {
                pos++;
                return Math.pow(base, parsePower());
            }
            return base;
        }
        function parseUnary() {
            if (s[pos] === '+') { pos++; return parseUnary(); }
            if (s[pos] === '-') { pos++; return -parseUnary(); }
            return parsePostfix();
        }
        function parsePostfix() {
            var val = parsePrimary();
            while (pos < s.length && s[pos] === '%') {
                pos++;
                val = val / 100;
            }
            return val;
        }
        function parsePrimary() {
            if (s[pos] === '(') {
                pos++;
                var val = parseExpr();
                if (s[pos] !== ')') throw new Error('Paréntesis sin cerrar');
                pos++;
                return val;
            }
            var mFunc = s.slice(pos).match(/^(sin|cos|tan|log|sqrt)\(/);
            if (mFunc) {
                pos += mFunc[1].length + 1;
                var arg = parseExpr();
                if (s[pos] !== ')') throw new Error('Paréntesis de función sin cerrar');
                pos++;
                return funcs[mFunc[1]](arg);
            }
            var mNum = s.slice(pos).match(/^(\d+(\.\d+)?|\.\d+)/);
            if (mNum) {
                pos += mNum[0].length;
                return parseFloat(mNum[0]);
            }
            throw new Error('Token inválido');
        }

        var res = parseExpr();
        if (pos !== s.length || !Number.isFinite(res)) throw new Error('Expresión inválida');
        return res;
    }

    function calcResult() {
        if (!calcInput) return;
        try {
            var r = evaluarExpresionSegura(calcInput);
            var fmt = formatearNumeroLimpio(r, 6);
            calcInput = fmt;
            actualizarDisplayCalc(fmt);
        } catch (e) {
            calcInput = '';
            actualizarDisplayCalc('Error');
        }
    }

    function iniciarTecladoCalculadora() {
        document.addEventListener('keydown', function (e) {
            var calcWin = document.getElementById('tool-calc');
            if (!calcWin || calcWin.style.display !== 'block') return;
            var tag = document.activeElement ? document.activeElement.tagName : '';
            if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') {
                if (document.activeElement.id !== 'calc-display') return;
            }
            if (/^[0-9.()%]$/.test(e.key)) {
                e.preventDefault();
                calcAppend(e.key);
            } else if (/^[+\-*/^]$/.test(e.key)) {
                e.preventDefault();
                calcOperate(e.key);
            } else if (e.key === 'Enter' || e.key === '=') {
                e.preventDefault();
                calcResult();
            } else if (e.key === 'Backspace') {
                e.preventDefault();
                calcBackspace();
            } else if (e.key === 'Escape') {
                e.preventDefault();
                calcClear();
            }
        });
    }

    function init() {
        iniciarArrastreVentanas();
        iniciarNotasPersistentes();
        loadTodos();
        actualizarOpcionesUnidad();
        iniciarTecladoCalculadora();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

    window.toggleDockBar = toggleDockBar;
    window.toggleTool = toggleTool;
    window.closeTool = closeTool;
    window.toggleSubMenu = toggleSubMenu;
    window.limpiarNota = limpiarNota;
    window.transformText = transformText;
    window.updateStats = updateStats;
    window.copyTransformed = copyTransformed;
    window.calcDiff = calcDiff;
    window.addDays = addDays;
    window.calcAge = calcAge;
    window.addTodo = addTodo;
    window.toggleTodo = toggleTodo;
    window.removeTodo = removeTodo;
    window.clearTodos = clearTodos;
    window.toggleRuler = toggleRuler;
    window.actualizarOpcionesUnidad = actualizarOpcionesUnidad;
    window.invertirUnidades = invertirUnidades;
    window.switchTab = switchTab;
    window.convertirUniversal = convertirUniversal;
    window.calcularClinica = calcularClinica;
    window.copiarUniversal = copiarUniversal;
    window.toggleCalcAngle = toggleCalcAngle;
    window.calcAppend = calcAppend;
    window.calcFunc = calcFunc;
    window.calcOperate = calcOperate;
    window.calcBackspace = calcBackspace;
    window.calcClear = calcClear;
    window.calcResult = calcResult;
})(window, document);

(function() {
    'use strict';

    const SoundFX = (function() {
        let ctx = null;
        let muted = localStorage.getItem('asic_snake_muted') === '1';

        function getContext() {
            if (!ctx) {
                const AudioCtx = window.AudioContext || window.webkitAudioContext;
                if (AudioCtx) ctx = new AudioCtx();
            }
            if (ctx && ctx.state === 'suspended') {
                ctx.resume();
            }
            return ctx;
        }

        function vibrar(patron) {
            if ('vibrate' in navigator) {
                try { navigator.vibrate(patron); } catch(e) {}
            }
        }

        return {
            isMuted: function() { return muted; },
            toggleMute: function() {
                muted = !muted;
                localStorage.setItem('asic_snake_muted', muted ? '1' : '0');
                return muted;
            },
            playTurn: function() {
                if (muted) return;
                const c = getContext();
                if (!c) return;
                try {
                    const osc = c.createOscillator();
                    const gain = c.createGain();
                    osc.type = 'triangle';
                    osc.frequency.setValueAtTime(240, c.currentTime);
                    osc.frequency.exponentialRampToValueAtTime(120, c.currentTime + 0.03);
                    gain.gain.setValueAtTime(0.04, c.currentTime);
                    gain.gain.exponentialRampToValueAtTime(0.0001, c.currentTime + 0.03);
                    osc.connect(gain);
                    gain.connect(c.destination);
                    osc.start();
                    osc.stop(c.currentTime + 0.03);
                } catch(e) {}
            },
            playEat: function() {
                vibrar(18);
                if (muted) return;
                const c = getContext();
                if (!c) return;
                try {
                    const now = c.currentTime;
                    const osc = c.createOscillator();
                    const gain = c.createGain();
                    osc.type = 'sine';
                    osc.frequency.setValueAtTime(523.25, now);
                    osc.frequency.setValueAtTime(659.25, now + 0.05);
                    gain.gain.setValueAtTime(0.12, now);
                    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.12);
                    osc.connect(gain);
                    gain.connect(c.destination);
                    osc.start();
                    osc.stop(now + 0.12);
                } catch(e) {}
            },
            playGolden: function() {
                vibrar([25, 20, 25]);
                if (muted) return;
                const c = getContext();
                if (!c) return;
                try {
                    const now = c.currentTime;
                    [523.25, 659.25, 783.99, 1046.50].forEach(function(freq, i) {
                        const osc = c.createOscillator();
                        const gain = c.createGain();
                        osc.type = 'triangle';
                        osc.frequency.setValueAtTime(freq, now + i * 0.05);
                        gain.gain.setValueAtTime(0.1, now + i * 0.05);
                        gain.gain.exponentialRampToValueAtTime(0.0001, now + (i + 1) * 0.07);
                        osc.connect(gain);
                        gain.connect(c.destination);
                        osc.start(now + i * 0.05);
                        osc.stop(now + (i + 1) * 0.07);
                    });
                } catch(e) {}
            },
            playGameOver: function() {
                vibrar([50, 40, 70]);
                if (muted) return;
                const c = getContext();
                if (!c) return;
                try {
                    const now = c.currentTime;
                    const osc = c.createOscillator();
                    const gain = c.createGain();
                    osc.type = 'sawtooth';
                    osc.frequency.setValueAtTime(280, now);
                    osc.frequency.exponentialRampToValueAtTime(65, now + 0.35);
                    gain.gain.setValueAtTime(0.18, now);
                    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.35);
                    osc.connect(gain);
                    gain.connect(c.destination);
                    osc.start(now);
                    osc.stop(now + 0.35);
                } catch(e) {}
            },
            playHighScore: function() {
                vibrar([30, 30, 50]);
                if (muted) return;
                const c = getContext();
                if (!c) return;
                try {
                    const now = c.currentTime;
                    [440, 554.37, 659.25, 880].forEach(function(freq, idx) {
                        const osc = c.createOscillator();
                        const gain = c.createGain();
                        osc.type = 'square';
                        osc.frequency.setValueAtTime(freq, now + idx * 0.08);
                        gain.gain.setValueAtTime(0.09, now + idx * 0.08);
                        gain.gain.exponentialRampToValueAtTime(0.0001, now + idx * 0.08 + 0.12);
                        osc.connect(gain);
                        gain.connect(c.destination);
                        osc.start(now + idx * 0.08);
                        osc.stop(now + idx * 0.08 + 0.12);
                    });
                } catch(e) {}
            },
            playSuccess: function() {
                vibrar([40, 30, 40]);
                if (muted) return;
                const c = getContext();
                if (!c) return;
                try {
                    const now = c.currentTime;
                    [523.25, 659.25, 783.99, 1046.50].forEach(function(freq, idx) {
                        const osc = c.createOscillator();
                        const gain = c.createGain();
                        osc.type = 'sine';
                        osc.frequency.setValueAtTime(freq, now + idx * 0.09);
                        gain.gain.setValueAtTime(0.15, now + idx * 0.09);
                        gain.gain.exponentialRampToValueAtTime(0.0001, now + idx * 0.09 + 0.22);
                        osc.connect(gain);
                        gain.connect(c.destination);
                        osc.start(now + idx * 0.09);
                        osc.stop(now + idx * 0.09 + 0.22);
                    });
                } catch(e) {}
            }
        };
    })();

    let usuarioJugando = false;
    let sistemaDisponible = false;
    let contando = false;

    function iniciarRecargaFinal() {
        if (contando) return;
        contando = true;

        if (bucleTimer) cancelAnimationFrame(bucleTimer);

        document.getElementById('vistaNormal').classList.add('d-none');
        document.getElementById('vistaJuego').classList.add('d-none');
        document.getElementById('contenedorRecarga').classList.remove('d-none');

        SoundFX.playSuccess();

        let tiempo = 10;
        const bar = document.getElementById('barraProgreso');
        const seg = document.getElementById('segundos');

        if (bar) bar.style.width = "100%";

        const temporizador = setInterval(function() {
            tiempo--;
            if (seg) seg.innerText = tiempo;
            if (bar) bar.style.width = (tiempo * 10) + "%";

            if (tiempo <= 0) {
                clearInterval(temporizador);
                window.location.reload();
            }
        }, 1000);
    }

    setInterval(function() {
        if (sistemaDisponible || contando) return;

        fetch(window.location.href, { method: 'HEAD', cache: 'no-store' })
        .then(function(response) {
            if (response.status === 200) {
                sistemaDisponible = true;
                iniciarRecargaFinal();
            }
        })
        .catch(function() {});
    }, 3500);

    const canvas = document.getElementById("juegoSnake");
    const ctx = canvas ? canvas.getContext("2d") : null;
    const grid = 16;
    const cols = 20;
    const rows = 20;

    let vibora = [];
    let dx = 1, dy = 0;
    let comida = { x: 5, y: 5 };
    let bonus = null;
    let contadorComida = 0;
    let puntos = 0;
    let record = parseInt(localStorage.getItem('asic_snake_record') || '0', 10);
    let particulas = [];
    let cambiandoDireccion = false;
    let juegoPausado = false;
    let juegoTerminado = false;
    let bucleTimer = null;
    let ultimoTiempo = 0;
    let velocidad = 120;

    const elPuntos = document.getElementById("puntosSnake");
    const elRecord = document.getElementById("recordSnake");
    const iconoSonido = document.getElementById("iconoSonido");
    const iconoPausa = document.getElementById("iconoPausa");

    if (elRecord) elRecord.innerText = record;
    actualizarIconoSonido();

    function actualizarIconoSonido() {
        if (!iconoSonido) return;
        if (SoundFX.isMuted()) {
            iconoSonido.className = "fas fa-volume-mute text-danger";
        } else {
            iconoSonido.className = "fas fa-volume-up text-primary";
        }
    }

    function inicializarJuego() {
        vibora = [
            { x: 10, y: 10 },
            { x: 9, y: 10 },
            { x: 8, y: 10 }
        ];
        dx = 1; dy = 0;
        puntos = 0;
        contadorComida = 0;
        bonus = null;
        particulas = [];
        cambiandoDireccion = false;
        juegoPausado = false;
        juegoTerminado = false;
        velocidad = 120;
        if (elPuntos) elPuntos.innerText = "0";
        if (iconoPausa) iconoPausa.className = "fas fa-pause";
        ponerComida();
        ultimoTiempo = performance.now();
        if (bucleTimer) cancelAnimationFrame(bucleTimer);
        bucleTimer = requestAnimationFrame(animarJuego);
    }

    function ponerComida() {
        let intentos = 0;
        let pos;
        while (intentos < 100) {
            pos = {
                x: Math.floor(Math.random() * cols),
                y: Math.floor(Math.random() * rows)
            };
            const colision = vibora.some(function(s) { return s.x === pos.x && s.y === pos.y; });
            if (!colision) break;
            intentos++;
        }
        comida = pos;
    }

    function crearBonus() {
        let intentos = 0;
        let pos;
        while (intentos < 100) {
            pos = {
                x: Math.floor(Math.random() * cols),
                y: Math.floor(Math.random() * rows)
            };
            const colision = vibora.some(function(s) { return s.x === pos.x && s.y === pos.y; });
            if (!colision && (pos.x !== comida.x || pos.y !== comida.y)) break;
            intentos++;
        }
        bonus = {
            x: pos.x,
            y: pos.y,
            tiempoRestante: 45
        };
    }

    function crearParticulas(x, y, color) {
        const px = x * grid + grid / 2;
        const py = y * grid + grid / 2;
        for (let i = 0; i < 8; i++) {
            const angulo = Math.random() * Math.PI * 2;
            const rapidez = Math.random() * 2.5 + 1.2;
            particulas.push({
                x: px,
                y: py,
                vx: Math.cos(angulo) * rapidez,
                vy: Math.sin(angulo) * rapidez,
                vida: 1.0,
                color: color
            });
        }
    }

    function actualizarLogica() {
        if (juegoPausado || juegoTerminado) return;
        cambiandoDireccion = false;

        const cabeza = { x: vibora[0].x + dx, y: vibora[0].y + dy };

        if (cabeza.x < 0 || cabeza.x >= cols || cabeza.y < 0 || cabeza.y >= rows || colisionCuerpo(cabeza)) {
            morir();
            return;
        }

        vibora.unshift(cabeza);

        if (cabeza.x === comida.x && cabeza.y === comida.y) {
            puntos += 10;
            contadorComida++;
            if (elPuntos) elPuntos.innerText = puntos;
            crearParticulas(comida.x, comida.y, '#38ef7d');
            SoundFX.playEat();

            if (puntos > record) {
                if (record === 0 || puntos === record + 10) SoundFX.playHighScore();
                record = puntos;
                localStorage.setItem('asic_snake_record', record.toString());
                if (elRecord) elRecord.innerText = record;
            }

            if (contadorComida % 5 === 0) {
                crearBonus();
            }

            if (velocidad > 70) velocidad -= 2;

            ponerComida();
        } else if (bonus && cabeza.x === bonus.x && cabeza.y === bonus.y) {
            puntos += 30;
            if (elPuntos) elPuntos.innerText = puntos;
            crearParticulas(bonus.x, bonus.y, '#fbbf24');
            SoundFX.playGolden();
            bonus = null;

            if (puntos > record) {
                record = puntos;
                localStorage.setItem('asic_snake_record', record.toString());
                if (elRecord) elRecord.innerText = record;
            }
        } else {
            vibora.pop();
        }

        if (bonus) {
            bonus.tiempoRestante--;
            if (bonus.tiempoRestante <= 0) bonus = null;
        }
    }

    function colisionCuerpo(c) {
        for (let i = 1; i < vibora.length; i++) {
            if (c.x === vibora[i].x && c.y === vibora[i].y) return true;
        }
        return false;
    }

    function morir() {
        juegoTerminado = true;
        SoundFX.playGameOver();
    }

    function dibujarJuego() {
        if (!ctx) return;
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        ctx.fillStyle = "#0c1322";
        ctx.fillRect(0, 0, canvas.width, canvas.height);

        ctx.strokeStyle = "rgba(255, 255, 255, 0.04)";
        ctx.lineWidth = 1;
        for (let i = 0; i <= cols; i++) {
            ctx.beginPath();
            ctx.moveTo(i * grid, 0);
            ctx.lineTo(i * grid, canvas.height);
            ctx.stroke();
        }
        for (let j = 0; j <= rows; j++) {
            ctx.beginPath();
            ctx.moveTo(0, j * grid);
            ctx.lineTo(canvas.width, j * grid);
            ctx.stroke();
        }

        dibujarManzana(ctx, comida.x, comida.y);

        if (bonus) {
            dibujarBonusDorado(ctx, bonus.x, bonus.y);
        }

        dibujarCulebraRealista(ctx);

        for (let k = particulas.length - 1; k >= 0; k--) {
            const p = particulas[k];
            p.x += p.vx;
            p.y += p.vy;
            p.vida -= 0.04;
            if (p.vida <= 0) {
                particulas.splice(k, 1);
            } else {
                ctx.save();
                ctx.globalAlpha = p.vida;
                ctx.fillStyle = p.color;
                ctx.beginPath();
                ctx.arc(p.x, p.y, 2, 0, Math.PI * 2);
                ctx.fill();
                ctx.restore();
            }
        }

        if (juegoTerminado) {
            ctx.fillStyle = "rgba(15, 23, 42, 0.88)";
            ctx.fillRect(0, 0, canvas.width, canvas.height);

            ctx.fillStyle = "#ef4444";
            ctx.font = "bold 20px -apple-system, sans-serif";
            ctx.textAlign = "center";
            ctx.fillText("¡FIN DEL JUEGO!", canvas.width / 2, canvas.height / 2 - 20);

            ctx.fillStyle = "#ffffff";
            ctx.font = "14px -apple-system, sans-serif";
            ctx.fillText("Puntos: " + puntos + "  |  Récord: " + record, canvas.width / 2, canvas.height / 2 + 8);

            ctx.fillStyle = "#38bdf8";
            ctx.font = "12px -apple-system, sans-serif";
            ctx.fillText("Toca la pantalla para reintentar", canvas.width / 2, canvas.height / 2 + 35);
        } else if (juegoPausado) {
            ctx.fillStyle = "rgba(15, 23, 42, 0.78)";
            ctx.fillRect(0, 0, canvas.width, canvas.height);

            ctx.fillStyle = "#38bdf8";
            ctx.font = "bold 22px -apple-system, sans-serif";
            ctx.textAlign = "center";
            ctx.fillText("PAUSA", canvas.width / 2, canvas.height / 2);
        }
    }

    function dibujarManzana(c, gx, gy) {
        const cx = gx * grid + grid / 2;
        const cy = gy * grid + grid / 2;
        const r = grid / 2 - 1.5;

        c.save();

        c.fillStyle = "rgba(0, 0, 0, 0.35)";
        c.beginPath();
        c.ellipse(cx, cy + r - 1, r * 0.8, r * 0.35, 0, 0, Math.PI * 2);
        c.fill();

        c.strokeStyle = "#854d0e";
        c.lineWidth = 1.8;
        c.lineCap = "round";
        c.beginPath();
        c.moveTo(cx, cy - r + 2);
        c.quadraticCurveTo(cx + 3, cy - r - 4, cx + 5, cy - r - 5);
        c.stroke();

        c.fillStyle = "#22c55e";
        c.beginPath();
        c.ellipse(cx + 4, cy - r - 3, 3, 1.6, Math.PI / 4, 0, Math.PI * 2);
        c.fill();

        const grad = c.createRadialGradient(cx - 2, cy - 2, 1, cx, cy, r + 2);
        grad.addColorStop(0, "#f87171");
        grad.addColorStop(0.35, "#ef4444");
        grad.addColorStop(0.85, "#dc2626");
        grad.addColorStop(1, "#991b1b");

        c.fillStyle = grad;
        c.beginPath();
        c.arc(cx - r * 0.35, cy, r * 0.65, 0, Math.PI * 2);
        c.arc(cx + r * 0.35, cy, r * 0.65, 0, Math.PI * 2);
        c.arc(cx, cy + r * 0.15, r * 0.65, 0, Math.PI * 2);
        c.fill();

        c.fillStyle = "rgba(255, 255, 255, 0.65)";
        c.beginPath();
        c.arc(cx - r * 0.35, cy - r * 0.3, 1.8, 0, Math.PI * 2);
        c.fill();

        c.restore();
    }

    function dibujarBonusDorado(c, gx, gy) {
        const cx = gx * grid + grid / 2;
        const cy = gy * grid + grid / 2;
        const pulso = (Math.sin(performance.now() / 140) + 1) * 0.5;
        const rExterior = grid / 2 + pulso * 1.5;
        const rInterior = rExterior * 0.45;

        c.save();
        c.shadowColor = "#f59e0b";
        c.shadowBlur = 10 + pulso * 6;

        c.fillStyle = "#fbbf24";
        c.strokeStyle = "#d97706";
        c.lineWidth = 1;
        c.beginPath();
        const rot = (performance.now() / 600) % (Math.PI * 2);
        for (let i = 0; i < 10; i++) {
            const ang = rot + (i * Math.PI) / 5;
            const dist = (i % 2 === 0) ? rExterior : rInterior;
            const px = cx + Math.cos(ang) * dist;
            const py = cy + Math.sin(ang) * dist;
            if (i === 0) c.moveTo(px, py);
            else c.lineTo(px, py);
        }
        c.closePath();
        c.fill();
        c.stroke();

        c.fillStyle = "#ffffff";
        c.beginPath();
        c.arc(cx, cy, 2, 0, Math.PI * 2);
        c.fill();

        c.restore();
    }

    function dibujarCulebraRealista(c) {
        if (!vibora || vibora.length === 0) return;

        const n = vibora.length;
        const t = performance.now();

        for (let i = n - 1; i >= 0; i--) {
            const seg = vibora[i];
            const px = seg.x * grid + grid / 2;
            const py = seg.y * grid + grid / 2;

            const factorTamano = (i === 0) ? 1.05 : Math.max(0.45, 1 - (i / n) * 0.55);
            const radio = (grid / 2 - 1) * factorTamano;

            if (i < n - 1) {
                const segSig = vibora[i + 1];
                const pxSig = segSig.x * grid + grid / 2;
                const pySig = segSig.y * grid + grid / 2;

                c.save();
                c.strokeStyle = (i % 2 === 0) ? "#15803d" : "#16a34a";
                c.lineWidth = radio * 1.85;
                c.lineCap = "round";
                c.beginPath();
                c.moveTo(px, py);
                c.lineTo(pxSig, pySig);
                c.stroke();
                c.restore();
            }

            if (i === 0) continue;

            c.save();
            const gradCuerpo = c.createRadialGradient(px - radio * 0.3, py - radio * 0.3, 1, px, py, radio);
            if (i % 2 === 0) {
                gradCuerpo.addColorStop(0, "#4ade80");
                gradCuerpo.addColorStop(0.5, "#22c55e");
                gradCuerpo.addColorStop(1, "#15803d");
            } else {
                gradCuerpo.addColorStop(0, "#86efac");
                gradCuerpo.addColorStop(0.5, "#16a34a");
                gradCuerpo.addColorStop(1, "#166534");
            }
            c.fillStyle = gradCuerpo;
            c.beginPath();
            c.arc(px, py, radio, 0, Math.PI * 2);
            c.fill();

            c.fillStyle = "rgba(255, 255, 255, 0.22)";
            c.beginPath();
            c.ellipse(px, py, radio * 0.5, radio * 0.25, Math.PI / 4, 0, Math.PI * 2);
            c.fill();
            c.restore();
        }

        const cabeza = vibora[0];
        const hx = cabeza.x * grid + grid / 2;
        const hy = cabeza.y * grid + grid / 2;
        const rCabeza = grid / 2 + 0.5;

        const anguloCabeza = Math.atan2(dy, dx);

        c.save();
        c.translate(hx, hy);
        c.rotate(anguloCabeza);

        if (!juegoTerminado && !juegoPausado) {
            const cicloLengua = Math.sin(t / 90);
            if (cicloLengua > 0.15) {
                const extension = (cicloLengua - 0.15) * 8 + 4;
                c.save();
                c.strokeStyle = "#ef4444";
                c.lineWidth = 1.3;
                c.lineCap = "round";
                c.beginPath();

                c.moveTo(rCabeza, 0);
                c.lineTo(rCabeza + extension, 0);

                c.lineTo(rCabeza + extension + 3.5, -2.5);
                c.moveTo(rCabeza + extension, 0);
                c.lineTo(rCabeza + extension + 3.5, 2.5);
                c.stroke();
                c.restore();
            }
        }

        const gradCabeza = c.createRadialGradient(-1, -1, 1, 0, 0, rCabeza + 2);
        gradCabeza.addColorStop(0, "#86efac");
        gradCabeza.addColorStop(0.3, "#34d399");
        gradCabeza.addColorStop(0.7, "#10b981");
        gradCabeza.addColorStop(1, "#047857");

        c.fillStyle = gradCabeza;
        c.beginPath();
        c.ellipse(1, 0, rCabeza + 1.2, rCabeza - 0.5, 0, 0, Math.PI * 2);
        c.fill();

        c.strokeStyle = "#064e3b";
        c.lineWidth = 0.8;
        c.stroke();

        c.fillStyle = "#064e3b";
        c.beginPath();
        c.arc(rCabeza - 1, -2, 0.7, 0, Math.PI * 2);
        c.arc(rCabeza - 1, 2, 0.7, 0, Math.PI * 2);
        c.fill();

        const posOjoY = 4.2;
        const posOjoX = 1.5;

        function dibujarOjo(y) {
            c.save();
            if (juegoTerminado) {

                c.strokeStyle = "#ef4444";
                c.lineWidth = 1.6;
                c.lineCap = "round";
                c.beginPath();
                c.moveTo(posOjoX - 2.5, y - 2.5);
                c.lineTo(posOjoX + 2.5, y + 2.5);
                c.moveTo(posOjoX + 2.5, y - 2.5);
                c.lineTo(posOjoX - 2.5, y + 2.5);
                c.stroke();
            } else {

                c.fillStyle = "#fbbf24";
                c.beginPath();
                c.ellipse(posOjoX, y, 2.8, 2.2, 0, 0, Math.PI * 2);
                c.fill();
                c.strokeStyle = "#78350f";
                c.lineWidth = 0.5;
                c.stroke();

                c.fillStyle = "#0f172a";
                c.beginPath();
                c.ellipse(posOjoX, y, 0.9, 1.8, 0, 0, Math.PI * 2);
                c.fill();

                c.fillStyle = "#ffffff";
                c.beginPath();
                c.arc(posOjoX - 0.7, y - 0.7, 0.6, 0, Math.PI * 2);
                c.fill();
            }
            c.restore();
        }

        dibujarOjo(-posOjoY);
        dibujarOjo(posOjoY);

        c.restore();
    }

    function animarJuego(ahora) {
        if (!usuarioJugando) return;
        if (!ultimoTiempo) ultimoTiempo = ahora;
        const delta = ahora - ultimoTiempo;

        if (delta >= velocidad) {
            actualizarLogica();
            ultimoTiempo = ahora;
        }

        dibujarJuego();
        bucleTimer = requestAnimationFrame(animarJuego);
    }

    function cambiarDireccion(nx, ny) {
        if (cambiandoDireccion || juegoPausado || juegoTerminado) return;
        if ((nx === 1 && dx === -1) || (nx === -1 && dx === 1)) return;
        if ((ny === 1 && dy === -1) || (ny === -1 && dy === 1)) return;

        dx = nx;
        dy = ny;
        cambiandoDireccion = true;
        SoundFX.playTurn();
    }

    const touchArea = document.getElementById("canvasTouchArea") || canvas;
    let touchStartX = 0;
    let touchStartY = 0;
    const UMBRAL_SWIPE = 22;

    if (touchArea) {
        touchArea.addEventListener('touchstart', function(e) {
            if (e.touches.length === 1) {
                touchStartX = e.touches[0].clientX;
                touchStartY = e.touches[0].clientY;
            }
        }, { passive: true });

        touchArea.addEventListener('touchend', function(e) {
            if (juegoTerminado) {
                inicializarJuego();
                return;
            }

            if (e.changedTouches.length === 1) {
                const deltaX = e.changedTouches[0].clientX - touchStartX;
                const deltaY = e.changedTouches[0].clientY - touchStartY;
                const absX = Math.abs(deltaX);
                const absY = Math.abs(deltaY);

                if (Math.max(absX, absY) > UMBRAL_SWIPE) {
                    if (absX > absY) {

                        if (deltaX > 0) cambiarDireccion(1, 0);
                        else cambiarDireccion(-1, 0);
                    } else {

                        if (deltaY > 0) cambiarDireccion(0, 1);
                        else cambiarDireccion(0, -1);
                    }
                } else if (absX < 8 && absY < 8) {

                    juegoPausado = !juegoPausado;
                    if (iconoPausa) {
                        iconoPausa.className = juegoPausado ? "fas fa-play text-success" : "fas fa-pause";
                    }
                }
            }
        }, { passive: true });
    }

    const btnAbrir = document.getElementById('btnAbrirJuego');
    const btnCerrar = document.getElementById('btnCerrarJuego');
    const btnPausa = document.getElementById('btnPausaJuego');
    const btnSonido = document.getElementById('btnSonidoJuego');

    if (btnAbrir) {
        btnAbrir.addEventListener('click', function() {
            document.getElementById('vistaNormal').classList.add('d-none');
            document.getElementById('vistaJuego').classList.remove('d-none');
            usuarioJugando = true;
            inicializarJuego();
        });
    }

    if (btnCerrar) {
        btnCerrar.addEventListener('click', function() {
            document.getElementById('vistaJuego').classList.add('d-none');
            document.getElementById('vistaNormal').classList.remove('d-none');
            usuarioJugando = false;
            if (bucleTimer) cancelAnimationFrame(bucleTimer);
        });
    }

    if (btnPausa) {
        btnPausa.addEventListener('click', function() {
            if (juegoTerminado) {
                inicializarJuego();
                return;
            }
            juegoPausado = !juegoPausado;
            if (iconoPausa) {
                iconoPausa.className = juegoPausado ? "fas fa-play text-success" : "fas fa-pause";
            }
        });
    }

    if (btnSonido) {
        btnSonido.addEventListener('click', function() {
            SoundFX.toggleMute();
            actualizarIconoSonido();
        });
    }

    const upBtn = document.getElementById('dpadUp');
    const downBtn = document.getElementById('dpadDown');
    const leftBtn = document.getElementById('dpadLeft');
    const rightBtn = document.getElementById('dpadRight');

    function bindBotonTactil(btn, fn) {
        if (!btn) return;
        btn.addEventListener('pointerdown', function(e) {
            e.preventDefault();
            fn();
        });
    }

    bindBotonTactil(upBtn, function() { cambiarDireccion(0, -1); });
    bindBotonTactil(downBtn, function() { cambiarDireccion(0, 1); });
    bindBotonTactil(leftBtn, function() { cambiarDireccion(-1, 0); });
    bindBotonTactil(rightBtn, function() { cambiarDireccion(1, 0); });

})();

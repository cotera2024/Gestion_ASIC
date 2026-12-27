window.iniciarParticulas = function (contenedor, cantidad) {
    const canvas = document.createElement('canvas');
    canvas.style.cssText = 'width:100%;height:100%;display:block';
    contenedor.appendChild(canvas);
    const ctx = canvas.getContext('2d');
    const DISTANCIA_MOUSE = 100;
    const INTERVALO_MS = 33;
    let ancho = 0, alto = 0;
    let mouse = null;

    function medir() {
        const escala = Math.min(window.devicePixelRatio || 1, 1.5);
        ancho = contenedor.clientWidth;
        alto = contenedor.clientHeight;
        canvas.width = ancho * escala;
        canvas.height = alto * escala;
        ctx.setTransform(escala, 0, 0, escala, 0, 0);
    }
    medir();
    window.addEventListener('resize', medir);
    window.addEventListener('pointermove', (e) => { mouse = { x: e.clientX, y: e.clientY }; });
    window.addEventListener('pointerout', () => { mouse = null; });

    const particulas = Array.from({ length: cantidad }, () => {
        const angulo = Math.random() * Math.PI * 2;
        const rapidez = 0.02 + Math.random() * 0.04;
        return { x: Math.random() * ancho, y: Math.random() * alto, vx: Math.cos(angulo) * rapidez, vy: Math.sin(angulo) * rapidez };
    });

    function dibujar() {
        ctx.clearRect(0, 0, ancho, alto);
        ctx.fillStyle = 'rgba(0, 210, 255, 0.4)';
        ctx.beginPath();
        for (const p of particulas) {
            let x = p.x, y = p.y;
            if (mouse) {
                const dx = x - mouse.x, dy = y - mouse.y;
                const distancia = Math.hypot(dx, dy);
                if (distancia > 0 && distancia < DISTANCIA_MOUSE) {
                    const empuje = DISTANCIA_MOUSE - distancia;
                    x += dx / distancia * empuje;
                    y += dy / distancia * empuje;
                }
            }
            ctx.moveTo(x + 3, y);
            ctx.arc(x, y, 3, 0, Math.PI * 2);
        }
        ctx.fill();
    }

    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
        dibujar();
        return;
    }

    let ultimo = performance.now();
    function cuadro(ahora) {
        requestAnimationFrame(cuadro);
        const pasado = ahora - ultimo;
        if (pasado < INTERVALO_MS) return;
        ultimo = ahora;

        const paso = Math.min(pasado, 100);
        for (const p of particulas) {
            p.x += p.vx * paso;
            p.y += p.vy * paso;
            if (p.x < 0 || p.x > ancho) { p.vx = -p.vx; p.x = Math.max(0, Math.min(ancho, p.x)); }
            if (p.y < 0 || p.y > alto) { p.vy = -p.vy; p.y = Math.max(0, Math.min(alto, p.y)); }
        }
        dibujar();
    }
    requestAnimationFrame(cuadro);
};

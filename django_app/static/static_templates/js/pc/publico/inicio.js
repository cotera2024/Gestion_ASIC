function initStars() {
    const canvas = document.getElementById('stars');
    if(!canvas) return;
    const ctx = canvas.getContext('2d');
    const jumbotron = canvas.parentElement;

    function resizeCanvas() {

        canvas.width = jumbotron.clientWidth;
        canvas.height = jumbotron.clientHeight;
    }

    resizeCanvas();
    window.addEventListener('resize', resizeCanvas);

    const stars = [];
    for (let i = 0; i < 100; i++) {
        stars.push({
            x: Math.random() * canvas.width,
            y: Math.random() * canvas.height,
            radius: Math.random() * 2 + 1,
            alpha: Math.random(),
            speed: Math.random() * 0.5 + 0.1,
            delta: Math.random() * 0.02
        });
    }

    function animate() {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        stars.forEach(star => {
            ctx.beginPath();
            ctx.arc(star.x, star.y, star.radius, 0, Math.PI * 2);
            ctx.fillStyle = `rgba(255,255,255,${star.alpha})`;
            ctx.fill();
            star.alpha += star.delta;
            if(star.alpha <= 0 || star.alpha >= 1) star.delta *= -1;
            star.y += star.speed;
            if(star.y > canvas.height) star.y = 0;
        });
        requestAnimationFrame(animate);
    }
    animate();
}

window.addEventListener('load', () => {
    const audio = document.getElementById('inicio-audio');
    if(audio) audio.play().catch(() => {});
    initStars();
});

    if (window.ASIC_Audio) {
        var promesa = window.ASIC_Audio.play('home');
        if (promesa) {
            promesa.then(function() {
                window.ASIC_Inicio_Ya_Sono = true;
            }).catch(function(error) {
                document.addEventListener('click', function() {
                    if (!window.ASIC_Inicio_Ya_Sono) {
                        window.ASIC_Audio.play('home');
                        window.ASIC_Inicio_Ya_Sono = true;
                    }
                }, { once: true });
            });
        }
    }

(function() {

    function crearEstrellas() {

        const main = document.querySelector('.main-content') || document.getElementById('main-content');

        if (main) {

            const estrellasViejas = main.querySelectorAll('.star');
            estrellasViejas.forEach(s => s.remove());

            const starCount = 80;

            for(let i = 0; i < starCount; i++){
                const star = document.createElement('div');
                star.classList.add('star');
                const size = Math.random() * 3 + 1;

                star.style.width = `${size}px`;
                star.style.height = `${size}px`;
                star.style.top = `${Math.random() * 100}%`;
                star.style.left = `${Math.random() * 100}%`;

                star.style.animationDuration = `${Math.random() * 3 + 2}s`;
                star.style.animationDelay = `${Math.random()}s`;

                main.appendChild(star);
            }
            console.log("Estrellas generadas correctamente.");
        } else {
            console.error("No se encontró #main-content para las estrellas");
        }
    }

    crearEstrellas();

})();

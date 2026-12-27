(function () {
    const raiz = document.documentElement;
    const sistema = window.matchMedia('(prefers-color-scheme: dark)');
    function aplicar() {
        const modo = raiz.dataset.modo;
        raiz.dataset.oscuro = modo === 'oscuro' || (modo === 'auto' && sistema.matches) ? '1' : '0';
    }
    window.asicAplicarModo = aplicar;
    sistema.addEventListener('change', aplicar);
    aplicar();
})();

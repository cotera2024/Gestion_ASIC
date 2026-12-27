(function () {
    const pendientes = {};
    window.cargarLibreria = function (url) {
        if (!pendientes[url]) {
            pendientes[url] = new Promise(function (resolver, rechazar) {
                const script = document.createElement('script');
                script.src = url;
                script.onload = resolver;
                script.onerror = function () {
                    delete pendientes[url];
                    rechazar(new Error('No se pudo cargar ' + url));
                };
                document.head.appendChild(script);
            });
        }
        return pendientes[url];
    };
})();

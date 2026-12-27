    const _rawTrabajadores = JSON.parse(document.getElementById("trabajadores-data-raw").textContent);
    window.TRABAJADORES_DATA = typeof _rawTrabajadores === "string" ? JSON.parse(_rawTrabajadores) : _rawTrabajadores;

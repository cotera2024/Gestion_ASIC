    const _rawTrabajadores = JSON.parse(document.getElementById("trabajadores-data-raw").textContent);
    var incapacitados_json = typeof _rawTrabajadores === "string" ? JSON.parse(_rawTrabajadores) : _rawTrabajadores;
    var trabajadores_json = incapacitados_json;
    window.trabajadores_json = trabajadores_json;
    window.incapacitados_json = incapacitados_json;

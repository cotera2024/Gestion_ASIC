    const _rawTrabajadores = JSON.parse(document.getElementById("trabajadores-data-raw").textContent);
    var suspendidos_json = typeof _rawTrabajadores === "string" ? JSON.parse(_rawTrabajadores) : _rawTrabajadores;
    var trabajadores_json = suspendidos_json;
    window.trabajadores_json = trabajadores_json;
    window.suspendidos_json = suspendidos_json;

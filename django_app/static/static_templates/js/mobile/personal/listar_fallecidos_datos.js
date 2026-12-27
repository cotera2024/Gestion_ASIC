    const _rawTrabajadores = JSON.parse(document.getElementById("trabajadores-data-raw").textContent);
    var fallecidos_json = typeof _rawTrabajadores === "string" ? JSON.parse(_rawTrabajadores) : _rawTrabajadores;
    var trabajadores_json = fallecidos_json;
    window.trabajadores_json = trabajadores_json;
    window.fallecidos_json = fallecidos_json;

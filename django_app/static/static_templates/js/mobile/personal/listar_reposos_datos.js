    const _rawTrabajadores = JSON.parse(document.getElementById("trabajadores-data-raw").textContent);
    var reposos_json = typeof _rawTrabajadores === "string" ? JSON.parse(_rawTrabajadores) : _rawTrabajadores;
    var trabajadores_json = reposos_json;
    window.trabajadores_json = trabajadores_json;
    window.reposos_json = reposos_json;

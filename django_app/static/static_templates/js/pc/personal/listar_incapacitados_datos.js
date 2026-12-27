        const _rawTrabajadores = JSON.parse(document.getElementById("trabajadores-data-raw").textContent);
        const trabajadores_json = typeof _rawTrabajadores === "string" ? JSON.parse(_rawTrabajadores) : _rawTrabajadores;
        window.trabajadores_json = trabajadores_json;
        window.incapacitados_json = trabajadores_json;

function _calcularDigitoRIF(letra, digitos) {
    var bases = { V: 4, E: 8, J: 12, P: 16, G: 20, C: 0 };
    var factores = [3, 2, 7, 6, 5, 4, 3, 2];
    var suma = bases[letra] || 0;
    for (var i = 0; i < 8; i++) {
        suma += parseInt(digitos.charAt(i), 10) * factores[i];
    }
    var residuo = suma % 11;
    var digito = 11 - residuo;
    if (digito >= 10) digito = 0;
    return digito;
}

function validarRIF(rif) {
    if (!rif || typeof rif !== 'string') {
        return { valido: false, mensaje: 'Debe ingresar un RIF.' };
    }
    var limpio = rif.replace(/[\s\.]/g, '').toUpperCase();
    var regex = /^([VEGJPC])[-]?([0-9]{1,8})[-]?([0-9])$/;
    var match = limpio.match(regex);
    if (!match) {
        return {
            valido: false,
            mensaje: 'Formato de RIF inválido. Debe ser Letra + 8 dígitos + dígito verificador. Ej: V-12345678-0'
        };
    }
    var letra = match[1];
    var digitosRaw = match[2];
    var digitoIngresado = parseInt(match[3], 10);
    var digitos = ('00000000' + digitosRaw).slice(-8);
    var digitoCalculado = _calcularDigitoRIF(letra, digitos);
    if (digitoIngresado !== digitoCalculado) {
        return {
            valido: false,
            mensaje: 'Dígito verificador incorrecto. Para ' + letra + '-' + digitos + ' el dígito correcto es ' + digitoCalculado + '.'
        };
    }
    return { valido: true, mensaje: 'RIF válido: ' + letra + '-' + digitos + '-' + digitoIngresado };
}

function validarPasaporte(pasaporte) {
    if (!pasaporte || typeof pasaporte !== 'string') {
        return { valido: false, mensaje: 'Debe ingresar un número de pasaporte.' };
    }
    var limpio = pasaporte.trim().toUpperCase();
    if (/^[A-Z]{2}[0-9]{7}$/.test(limpio)) {
        return { valido: true, mensaje: 'Pasaporte válido.' };
    }
    return {
        valido: false,
        mensaje: 'Formato de pasaporte inválido. Debe ser 2 letras + 7 dígitos. Ej: AA1234567'
    };
}

function validarNumeroMilitar(valor) {
    var str = String(valor || '').trim();
    if (!str) return { valido: true, mensaje: '' };
    if (/^[0-9]{6,8}$/.test(str)) {
        return { valido: true, mensaje: 'Número militar válido.' };
    }
    return {
        valido: false,
        mensaje: 'Debe contener entre 6 y 8 dígitos numéricos. Ej: 28123456'
    };
}

function validarRangoFechas(inicio, fin) {
    if (!inicio || !fin) return { valido: true, mensaje: '' };
    var d1 = new Date(inicio), d2 = new Date(fin);
    if (isNaN(d1) || isNaN(d2)) return { valido: false, mensaje: 'Fechas inválidas.' };
    if (d2 < d1) {
        return { valido: false, mensaje: 'La fecha de fin no puede ser anterior a la fecha de inicio.' };
    }
    return { valido: true, mensaje: '' };
}

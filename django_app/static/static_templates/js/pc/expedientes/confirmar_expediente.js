    try {
        Object.keys(sessionStorage).forEach(function(k) {
            if (k.indexOf('asic_trabajador_draft') !== -1) {
                sessionStorage.removeItem(k);
            }
        });
    } catch(e) {}

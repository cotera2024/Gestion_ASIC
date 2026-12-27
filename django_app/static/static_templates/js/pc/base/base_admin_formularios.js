function inicializarMascaraTelefono() {
    document.addEventListener('input', function(e) {
        const input = e.target;
        if (!input || !input.matches) return;
        if (input.matches('input[name="telefono"], #id_telefono, input[type="tel"], input[name$="-telefono"]')) {
            let val = input.value.replace(/\D/g, '');
            if (val.length > 11) {
                val = val.substring(0, 11);
            }
            if (val.length > 4) {
                input.value = val.substring(0, 4) + '-' + val.substring(4);
            } else {
                input.value = val;
            }
        }
    });
}

function inicializarProteccionFormularios() {
    window._formModificado = false;

    document.addEventListener('input', function(e) {
        const form = e.target.closest('form');
        if (form && form.method && form.method.toUpperCase() === 'POST') {
            if (!form.matches('.no-dirty-check, form[role="search"], form[action*="logout"], .dataTable-filter-form')) {
                window._formModificado = true;
            }
        }
    });

    document.addEventListener('change', function(e) {
        const form = e.target.closest('form');
        if (form && form.method && form.method.toUpperCase() === 'POST') {
            if (!form.matches('.no-dirty-check, form[role="search"], form[action*="logout"], .dataTable-filter-form')) {
                window._formModificado = true;
            }
        }
    });

    document.addEventListener('submit', function() {
        window._formModificado = false;
    });

    window.addEventListener('beforeunload', function(e) {
        if (window._formModificado) {
            e.preventDefault();
            e.returnValue = 'Tienes cambios no guardados en el formulario. ¿Seguro que deseas salir?';
            return e.returnValue;
        }
    });
}

document.addEventListener('DOMContentLoaded', function() {
    inicializarMascaraTelefono();
    inicializarProteccionFormularios();
});

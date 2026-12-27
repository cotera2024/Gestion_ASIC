(function() {
    function getJQuery() { return window.jqMaestro || window.jQuery || window.$; }

    function init() {
        var $ = getJQuery();
        if (!$ || !$.fn || !$.fn.DataTable || !window.initTablaPersonalMobile) {
            setTimeout(init, 100);
            return;
        }

        var dataSet = window.jubilados_json || window.trabajadores_json || [];
        window.table = window.initTablaPersonalMobile({
            tableId: '#tabla-jubilados',
            dataSet: dataSet,
            emptyText: 'No hay trabajadores jubilados registrados'
        });
    }

    init();
})();

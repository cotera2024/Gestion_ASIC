(function() {
    function getJQuery() { return window.jqMaestro || window.jQuery || window.$; }

    function init() {
        var $ = getJQuery();
        if (!$ || !$.fn || !$.fn.DataTable || !window.initTablaPersonalMobile) {
            setTimeout(init, 100);
            return;
        }

        var dataSet = window.egresados_json || window.trabajadores_json || [];
        window.table = window.initTablaPersonalMobile({
            tableId: '#tabla-egresados',
            dataSet: dataSet,
            emptyText: 'No hay trabajadores egresados registrados'
        });
    }

    init();
})();

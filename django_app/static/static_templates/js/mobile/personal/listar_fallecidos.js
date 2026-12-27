(function() {
    function getJQuery() { return window.jqMaestro || window.jQuery || window.$; }

    function init() {
        var $ = getJQuery();
        if (!$ || !$.fn || !$.fn.DataTable || !window.initTablaPersonalMobile) {
            setTimeout(init, 100);
            return;
        }

        var dataSet = window.fallecidos_json || window.trabajadores_json || [];
        window.table = window.initTablaPersonalMobile({
            tableId: '#tabla-fallecidos',
            dataSet: dataSet,
            emptyText: 'No hay trabajadores fallecidos registrados'
        });
    }

    init();
})();

    const _rawTrabajadores = JSON.parse(document.getElementById("trabajadores-data-raw").textContent);
    window.TRABAJADORES_DATA = typeof _rawTrabajadores === "string" ? JSON.parse(_rawTrabajadores) : _rawTrabajadores;

(function() {

    var $ = window.jqMaestro || window.jQuery || window.$;

    var selectedWorkersMap = new Map();

    var filterTimeout = null;

    var filterElements = {};

    function safe(val) { return val ? escaparHtml(val) : '-'; }
    var mainTable = null;
    var pinnedTable = null;

    function getCurrentFilterValues() {
        var filters = {};
        for (var key in filterElements) {
            if (filterElements[key] && filterElements[key].value !== "") {
                filters[key] = filterElements[key].value;
            }
        }
        return filters;
    }

    function initDataTable() {
        if (!$ || !$.fn || !$.fn.DataTable) {

            setTimeout(initDataTable, 100);
            return;
        }

        if (!document.getElementById("filtro-cargo")) {
            setTimeout(initDataTable, 100);
            return;
        }

        filterElements = {
            cargo_nombre: document.getElementById("filtro-cargo"),
            funciones_descripcion: document.getElementById("filtro-funciones"),
            dependencia: document.getElementById("filtro-dependencia"),
            grado_instruccion_nombre: document.getElementById("filtro-grado"),
            tipo_personal: document.getElementById("filtro-tipo"),
            estatus: document.getElementById("filtro-estatus")
        };

        $.fn.dataTable.ext.search.push(function(settings, data, dataIndex, rowData) {

            if (settings.nTable.id !== "tabla-trabajadores") return true;

            var nombreBusqueda = ($("#f_nombre").val() || "").toLowerCase();
            var cedulaBusqueda = ($("#f_cedula").val() || "").toLowerCase();

            var filtrosDinamicos = getCurrentFilterValues();

            for (var key in filtrosDinamicos) {
                if ((rowData[key] || "") !== filtrosDinamicos[key]) {
                    return false;
                }
            }

            if (nombreBusqueda || cedulaBusqueda) {
                var nombreCompleto = (rowData.nombres + " " + rowData.apellidos).toLowerCase();
                var cedulaYCodigo = (rowData.cedula || "") + " " + (rowData.codigo || "");

                if (nombreBusqueda && nombreCompleto.indexOf(nombreBusqueda) === -1) return false;
                if (cedulaBusqueda && cedulaYCodigo.indexOf(cedulaBusqueda) === -1) return false;
            }

            return true;
        });

        if ($.fn.DataTable.isDataTable("#tabla-trabajadores")) {
            $("#tabla-trabajadores").DataTable().destroy();
            $("#tabla-trabajadores").empty();
        }
        if ($.fn.DataTable.isDataTable("#pinned-table")) {
            $("#pinned-table").DataTable().destroy();
            $("#pinned-table tbody").empty();
        }

        var trabajadoresData = window.TRABAJADORES_DATA || window.trabajadores_json || [];

        mainTable = $("#tabla-trabajadores").DataTable({
            data: trabajadoresData,
            deferRender: true,
            scrollY: "55vh",
            scrollX: true,
            scroller: {
                loadingIndicator: false,
                displayBuffer: 4,
                boundaryScale: 0.5,
                serverWait: 50
            },
            dom: "ti",
            ordering: false,
            language: {
                zeroRecords: "No se encontraron coincidencias",
                info: "Mostrando _START_ a _END_ de _TOTAL_ registros",
                infoFiltered: "(filtrado)"
            },
            columns: [

                {
                    data: null,
                    width: "30px",
                    render: function(data, type, row, meta) {
                        return meta.row + 1;
                    }
                },

                {
                    data: "id",
                    width: "80px",
                    render: function(id) {
                        var editUrl = (window.URL_EDITAR_BASE || "/trabajadores/registrar/0/").replace("0", id);
                        var expedienteUrl = (window.URL_EXPEDIENTE_BASE || "/expedientes/trabajador/0/").replace("0", id);
                        var checked = selectedWorkersMap.has(id.toString()) ? "checked" : "";
                        return `
                            <div class="d-flex align-items-center justify-content-center btn-action-wrapper">
                                <div class="check-action-wrapper">
                                    <input type="checkbox" class="select-row" value="${id}" ${checked} title="Seleccionar para exportar a Excel">
                                </div>
                                <a href="${expedienteUrl}" class="btn-expediente btn btn-sm btn-info text-white mr-1 shadow-sm" style="padding:1px 5px; font-size:10px;" title="Ver expediente digital completo">
                                    <i class="fas fa-folder-open"></i>
                                </a>
                                <a href="${editUrl}" class="edit-btn btn btn-sm btn-primary shadow-sm" style="padding:1px 5px; font-size:10px;" title="Editar datos del trabajador">
                                    <i class="fas fa-pen"></i>
                                </a>
                            </div>
                        `;
                    }
                },
                { data: "nombres", className: "font-weight-bold", render: safe },
                { data: "apellidos", className: "font-weight-bold", render: safe },
                { data: "cedula", render: safe },
                { data: "sexo" },
                { data: "edad" },
                { data: "fecha_nacimiento_str", defaultContent: "-", render: safe },
                { data: "telefono", defaultContent: "-", render: safe },
                { data: "correo", defaultContent: "-", render: safe },
                { data: "direccion", defaultContent: "-", render: safe },
                { data: "centro_votacion", defaultContent: "-", render: safe },
                { data: "grado_instruccion_nombre", defaultContent: "-", render: safe },
                {
                    data: "cargo_nombre",
                    defaultContent: "-",
                    render: function(value) {
                        return value ? escaparHtml(value.substring(0, 30)) : "-";
                    }
                },
                {
                    data: "tipo_personal",
                    defaultContent: "-",
                    render: function(value) {
                        return value ? escaparHtml(value.toUpperCase()) : "-";
                    }
                },
                {
                    data: "funciones_descripcion",
                    defaultContent: "-",
                    render: function(value) {
                        return value ? escaparHtml(value.substring(0, 30)) : "-";
                    }
                },
                { data: "dependencia", defaultContent: "-", render: safe },
                {
                    data: "estatus",
                    render: function(value) {
                        var badgeClass = (value === "ACTIVO") ? "bg-success" : "bg-secondary";
                        return `<span class="badge ${badgeClass}" style="font-size:9px;">${escaparHtml(value)}</span>`;
                    }
                },
                { data: "codigo", defaultContent: "-", render: safe },
                { data: "ubicacion_fisica", defaultContent: "-", render: safe },
                { data: "fecha_ingreso_str", defaultContent: "-", render: safe },
                { data: "años_servicio", className: "text-center", defaultContent: "-" },
                { data: "fecha_egreso_str", defaultContent: "-", render: safe },
                { data: "serial_carnet", defaultContent: "-", render: safe },
                { data: "codigo_carnet", defaultContent: "-", render: safe },
                { data: "motivo_egreso", defaultContent: "-", render: safe }
            ],
            drawCallback: function() {

                $(".select-row:checked").closest("tr").addClass("table-primary");
            }
        });

        pinnedTable = $("#pinned-table").DataTable({
            data: [],
            deferRender: true,
            scrollY: "50vh",
            scrollX: true,
            scroller: {
                loadingIndicator: false,
                displayBuffer: 4,
                boundaryScale: 0.5
            },
            dom: "ti",
            ordering: false,
            language: {
                zeroRecords: "No hay trabajadores seleccionados",
                info: "Seleccionados: _TOTAL_"
            },
            columns: [
                {
                    data: null,
                    width: "30px",
                    render: function() {
                        return '<i class="fas fa-thumbtack text-primary"></i>';
                    }
                },
                {
                    data: "id",
                    width: "60px",
                    className: "text-center",
                    render: function(id) {
                        return `
                            <div class="btn-action-wrapper">
                                <div class="check-action-wrapper" style="display:inline-block!important">
                                    <i class="fas fa-times remove-pinned text-danger" style="cursor:pointer" data-id="${id}"></i>
                                </div>
                            </div>
                        `;
                    }
                },
                {
                    data: null,
                    render: function(row) {
                        return escaparHtml(row.nombres + " " + row.apellidos);
                    }
                },
                { data: "cedula", render: safe },
                { data: "cargo_nombre", defaultContent: "-", render: safe }
            ]
        });

        $(".filtro-texto").off("keyup").on("keyup", function() {
            clearTimeout(filterTimeout);
            filterTimeout = setTimeout(function() {
                mainTable.draw();
            }, 300);
        });

        $(".filtro-dinamico").off("change").on("change", function() {
            actualizarOpcionesFiltros(this.id);
            mainTable.draw();
        });

        function actualizarOpcionesFiltros(cambiadoId) {
            var filtrosActuales = getCurrentFilterValues();
            var datosFiltrados = (window.TRABAJADORES_DATA || window.trabajadores_json || []).filter(function(item) {
                for (var key in filtrosActuales) {
                    if ((item[key] || "") !== filtrosActuales[key]) return false;
                }
                return true;
            });

            for (var key in filterElements) {
                var selectEl = filterElements[key];
                if (!selectEl || selectEl.id === cambiadoId) continue;

                var valorActual = selectEl.value;
                var valoresUnicos = new Set();
                for (var i = 0; i < datosFiltrados.length; i++) {
                    var valor = datosFiltrados[i][key];
                    if (valor) valoresUnicos.add(valor);
                }

                var opciones = '<option value="">' + (selectEl.options[0] ? selectEl.options[0].text : "Todos...") + "</option>";
                var valoresArray = Array.from(valoresUnicos).sort();
                for (var j = 0; j < valoresArray.length; j++) {
                    var v = valoresArray[j];
                    opciones += '<option value="' + v + '">' + v + "</option>";
                }

                selectEl.innerHTML = opciones;
                if (valoresUnicos.has(valorActual)) {
                    selectEl.value = valorActual;
                } else {
                    selectEl.value = "";
                }
            }
        }

        window.limpiarFiltros = function() {
            $(".filtro-dinamico").val("").trigger("change");
            $(".filtro-texto").val("");
            mainTable.draw();
        };

        $("#toggle-expedientes").off("click").on("click", function() {
            $("#tabla-wrapper-main").toggleClass("show-exp-mode");
            $(this).toggleClass("active btn-info btn-outline-info");
            if (mainTable) mainTable.columns.adjust();
        });

        $("#toggle-editar").off("click").on("click", function() {
            $("#tabla-wrapper-main").toggleClass("show-edit-mode");
            $(this).toggleClass("active btn-success btn-outline-success");
            if (mainTable) mainTable.columns.adjust();
        });

        $("#btn-start-export").off("click").click(function() {
            $(this).hide();
            $("#export-controls").css("display", "flex");
            $(".planilla-contenedor table, #pinned-table").addClass("mode-export-active");
            if (selectedWorkersMap.size > 0) {
                $("#pinned-container").show();
                pinnedTable.columns.adjust();
            }
            mainTable.columns.adjust();
        });

        $("#btn-cancel-export").off("click").click(function() {
            $("#export-controls").hide();
            $("#btn-start-export").show();
            $("#pinned-container").hide();
            $(".planilla-contenedor table, #pinned-table").removeClass("mode-export-active");
            selectedWorkersMap.clear();
            actualizarTablaPinned();
            $(".select-row").prop("checked", false).closest("tr").removeClass("table-primary");
        });

        $("#tabla-trabajadores tbody").off("change", ".select-row").on("change", ".select-row", function() {
            var $checkbox = $(this);
            var id = $checkbox.val().toString();
            var $row = $checkbox.closest("tr");
            var rowData = mainTable.row($row).data();

            if ($checkbox.is(":checked")) {
                selectedWorkersMap.set(id, rowData);
                $row.addClass("table-primary");
            } else {
                selectedWorkersMap.delete(id);
                $row.removeClass("table-primary");
            }
            actualizarTablaPinned();
        });

        $("#pinned-table tbody").off("click", ".remove-pinned").on("click", ".remove-pinned", function() {
            var id = $(this).data("id").toString();
            selectedWorkersMap.delete(id);
            $('#tabla-trabajadores .select-row[value="' + id + '"]')
                .prop("checked", false)
                .closest("tr")
                .removeClass("table-primary");
            actualizarTablaPinned();
        });

        $("#btn-select-visible").off("click").click(function() {
            var visibleRows = mainTable.rows({ filter: "applied" }).data().toArray();
            for (var i = 0; i < visibleRows.length; i++) {
                var row = visibleRows[i];
                selectedWorkersMap.set(row.id.toString(), row);
            }
            $(".select-row:not(:checked)").prop("checked", true).closest("tr").addClass("table-primary");
            actualizarTablaPinned();
        });

        $("#btn-clear-selection").off("click").click(function() {
            selectedWorkersMap.clear();
            actualizarTablaPinned();
            $(".select-row").prop("checked", false).closest("tr").removeClass("table-primary");
        });

        $("#btn-confirm-export").off("click").click(function() {
            if (selectedWorkersMap.size === 0) {
                alert("Seleccione trabajadores para exportar.");
                return;
            }
            $("#modalCampos").css("display", "flex");
        });

        window.closeExportModal = function() {
            $("#modalCampos").hide();
        };

        $("#select_all_columns").change(function() {
            $(".col-field").prop("checked", this.checked);
        });

        window.confirmExport = function() {
            var idsSeleccionados = Array.from(selectedWorkersMap.keys()).join(",");
            var columnasSeleccionadas = [];

            $(".col-field:checked").each(function() {
                columnasSeleccionadas.push($(this).val());
            });

            $("#selected_ids_input").val(idsSeleccionados);
            $("#selected_columns_input").val(columnasSeleccionadas.join(","));

            closeExportModal();

            if ($("#excel-reactor-overlay").length) {
                $(".excel-reactor-subtitle").text("Preparando " + selectedWorkersMap.size + " registros...");
            } else {
                $("body").append(`
                    <div id="excel-reactor-overlay" style="display:none;">
                        <div class="excel-reactor-container">
                            <div class="excel-reactor-ring-outer"></div>
                            <div class="excel-reactor-ring-inner"></div>
                            <div class="excel-reactor-core">
                                <i class="fas fa-file-excel"></i>
                            </div>
                        </div>
                        <h2 class="excel-reactor-title">Generando Excel</h2>
                        <p class="excel-reactor-subtitle">Preparando ${selectedWorkersMap.size} registros...</p>
                    </div>
                `);
            }

            $("#excel-reactor-overlay").css("display", "flex").hide().fadeIn(300);

            var form = document.getElementById("export-wrapper-form");
            var formData = new FormData(form);

            fetch(form.action || window.location.href, {
                method: form.method || "POST",
                body: formData
            })
            .then(function(response) {
                if (!response.ok) throw new Error("Error en el servidor.");
                var filename = "Trabajadores_Export.xlsx";
                var contentDisposition = response.headers.get("Content-Disposition");
                if (contentDisposition && contentDisposition.indexOf("attachment") !== -1) {
                    var match = /filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/.exec(contentDisposition);
                    if (match != null && match[1]) {
                        filename = match[1].replace(/['"]/g, "");
                    }
                }
                return response.blob().then(function(blob) {
                    return { blob: blob, filename: filename };
                });
            })
            .then(function(result) {
                var url = window.URL.createObjectURL(result.blob);
                var link = document.createElement("a");
                link.style.display = "none";
                link.href = url;
                link.download = result.filename;
                document.body.appendChild(link);
                link.click();
                setTimeout(function() {
                    document.body.removeChild(link);
                    window.URL.revokeObjectURL(url);
                }, 5000);

                $("#excel-reactor-overlay").fadeOut(500);
            })
            .catch(function(error) {
                console.error(error);
                alert("Hubo un fallo generando el documento.");
                $("#excel-reactor-overlay").fadeOut(500);
            });
        };

        setTimeout(function() {
            $("#tabla-container").css("opacity", "1");
            if (mainTable) mainTable.columns.adjust();

            try {
                var urlParams = new URLSearchParams(window.location.search);
                var cedulaParam = urlParams.get('cedula');
                var nombreParam = urlParams.get('nombre') || urlParams.get('q');
                var huboFiltro = false;

                if (cedulaParam) {
                    var fCed = document.getElementById("f_cedula");
                    if (fCed) {
                        fCed.value = cedulaParam;
                        huboFiltro = true;
                    }
                }
                if (nombreParam) {
                    var fNom = document.getElementById("f_nombre");
                    if (fNom) {
                        fNom.value = nombreParam;
                        huboFiltro = true;
                    }
                }
                if (huboFiltro && mainTable) {
                    mainTable.draw();
                }
            } catch(e) {
                console.warn("Error leyendo parámetros de búsqueda URL:", e);
            }
        }, 200);

        function actualizarTablaPinned() {
            $("#count-sel").text(selectedWorkersMap.size);
            $("#pinned-badge-count").text(selectedWorkersMap.size);

            if (selectedWorkersMap.size === 0) {
                $("#pinned-container").hide();
                pinnedTable.clear().draw();
                return;
            }

            if ($("#export-controls").is(":visible")) {
                $("#pinned-container").show();
            }

            var datosSeleccionados = Array.from(selectedWorkersMap.values());
            pinnedTable.clear().rows.add(datosSeleccionados).draw(false);
            pinnedTable.columns.adjust();
        }
    }

    initDataTable();
})();

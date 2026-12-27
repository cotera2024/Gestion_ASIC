(function() {

    var $ = window.jqMaestro || window.jQuery || window.$;

    var selectedWorkersMap = new Map();

    var filterTimeout = null;

    var filterElements = {};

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
        window.trabajadores_json = trabajadoresData;

        mainTable = $("#tabla-trabajadores").DataTable({
            data: trabajadoresData,
            deferRender: true,
            scrollY: Math.max(320, window.innerHeight - $("#tabla-trabajadores").offset().top - 90) + "px",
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
                    render: function(row, type) {
                        if (type !== "display") return window.searchTextoTrabajador(row);
                        var id = row.id;
                        var editUrl = (window.URL_EDITAR_BASE || "/trabajadores/registrar/0/").replace("0", id);
                        var expedienteUrl = (window.URL_EXPEDIENTE_BASE || "/expedientes/trabajador/0/").replace("0", id);
                        var checked = selectedWorkersMap.has(id.toString()) ? "checked" : "";
                        return '<div class="busqueda-acciones btn-action-wrapper">' +
                            '<span class="check-action-wrapper"><input type="checkbox" class="select-row" value="' + id + '" ' + checked + ' aria-label="Seleccionar"></span>' +
                            '<a href="' + expedienteUrl + '" class="btn-expediente btn btn-sm btn-info text-white" title="Expediente"><i class="fas fa-folder-open"></i></a>' +
                            '<a href="' + editUrl + '" class="edit-btn btn btn-sm btn-primary" title="Editar"><i class="fas fa-pen"></i></a>' +
                            '</div>' + window.renderTarjetaTrabajador(row);
                    }
                }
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
                { data: "cedula", render: function(v) { return escaparHtml(v); } },
                { data: "cargo_nombre", defaultContent: "-", render: function(v) { return v ? escaparHtml(v) : "-"; } }
            ]
        });

        $("#tabla-trabajadores tbody").off("click", ".js-tarjeta-trabajador").on("click", ".js-tarjeta-trabajador", function(e) {
            if (!$("#tabla-trabajadores").hasClass("mode-export-active")) return;
            e.stopPropagation();
            $(this).closest("td").find(".select-row").trigger("click");
        });

        $(".filtro-texto").off("keyup input").on("input", function() {
            clearTimeout(filterTimeout);
            filterTimeout = setTimeout(function() {
                mainTable.draw();
            }, 220);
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
            if (mainTable) mainTable.draw();
        };

        window.setMode = function(mode) {
            var wrapper = $("#tabla-wrapper-main, .table-responsive, #tabla-trabajadores_wrapper");
            $(".btn-chip.mode-select, .btn-chip.mode-edit, .btn-chip.mode-view").removeClass("active");

            if (mode === 'select') {
                $("#btn-mode-select").addClass("active");
                wrapper.removeClass("show-edit-mode show-exp-mode");
                $("#export-controls").css("display", "flex");
                $("table, #tabla-trabajadores").addClass("mode-export-active");
            } else if (mode === 'edit') {
                $("#btn-mode-edit").addClass("active");
                wrapper.addClass("show-edit-mode").removeClass("show-exp-mode");
                $("table, #tabla-trabajadores").removeClass("mode-export-active");
                $("#export-controls").hide();
            } else if (mode === 'view') {
                $("#btn-mode-view").addClass("active");
                wrapper.addClass("show-exp-mode").removeClass("show-edit-mode");
                $("table, #tabla-trabajadores").removeClass("mode-export-active");
                $("#export-controls").hide();
            }
            if (mainTable) mainTable.columns.adjust();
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

        $("#btn-confirm-export, #btn-pre-confirm").off("click").click(function() {
            if (selectedWorkersMap.size === 0) {
                if (window.showToast) {
                    window.showToast('warning', 'Faltan Datos', 'Seleccione trabajadores para exportar.', 3000);
                } else if (typeof Swal !== 'undefined') {
                    Swal.fire({
                        toast: true,
                        position: 'top-end',
                        title: 'Faltan Datos',
                        text: 'Seleccione trabajadores para exportar.',
                        icon: 'warning',
                        showConfirmButton: false,
                        timer: 3000,
                        timerProgressBar: true
                    });
                } else {
                    alert("Seleccione trabajadores para exportar.");
                }
                return;
            }
            if (typeof $("#modalCampos").modal === 'function') {
                $("#modalCampos").modal("show");
            } else {
                $("#modalCampos").show();
            }
        });

        $("#btn-descarga-final").off("click").click(function() {
            confirmExport();
        });

        window.closeExportModal = function() {
            if (typeof $("#modalCampos").modal === 'function') {
                $("#modalCampos").modal("hide");
            } else {
                $("#modalCampos").hide();
            }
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
            if (window.ASICNativo && form) {
                $("#excel-reactor-overlay").fadeOut(200);
                form.submit();
                return;
            }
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

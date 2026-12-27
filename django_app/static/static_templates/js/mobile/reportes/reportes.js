(function() {
    let reportesInitialized = false;
    let historicalChartInstance = null;
    let anualLabels, anualIngresos, anualEgresos, anualJubilados, anualFallecidos;
    let mensualLabels, mensualIngresos, mensualEgresos, mensualJubilados, mensualFallecidos;
    window._infiniteLists = [];
    class InfiniteList {
        constructor(containerId, apiTypeParam, renderType = "normal") {
            this.container = document.getElementById(containerId);
            this.apiTypeParam = apiTypeParam;
            this.renderType = renderType;
            this.page = 1;
            this.loading = false;
            this.hasMore = true;
            this.ticking = false;
            this.baseUrl = "/api/reporte-scroll/";
            this.abortController = null;
            this.resetting = false;
            this.scrollHandler = null;
            if (!this.container) return;
            this.scrollHandler = () => {
                if (this.ticking) return;
                window.requestAnimationFrame(() => {
                    if (this.container.offsetParent !== null && this.container.scrollTop + this.container.clientHeight >= this.container.scrollHeight - 60) {
                        this.loadMore();
                    }
                    this.ticking = false;
                });
                this.ticking = true;
            };
            this.container.addEventListener("scroll", this.scrollHandler);
            window._infiniteLists.push(this);
            this.loadMore();
        }
        async loadMore() {
            if (this.loading || !this.hasMore) return;
            this.loading = true;
            if (this.abortController) {
                this.abortController.abort();
            }
            this.abortController = new AbortController;
            const signal = this.abortController.signal;
            try {
                const response = await fetch(`${this.baseUrl}?tipo=${this.apiTypeParam}&page=${this.page}`, {
                    signal: signal
                });
                if (!response.ok) throw new Error("Error red");
                const result = await response.json();
                if (this.resetting) return;
                if (result.data && result.data.length > 0) {
                    this.renderBatch(result.data);
                    if (result.has_next) {
                        this.page = result.next_page;
                    } else {
                        this.hasMore = false;
                    }
                } else {
                    this.hasMore = false;
                }
            } catch (error) {
                if (error.name === "AbortError") return;
                console.error(error);
                this.hasMore = false;
            } finally {
                this.loading = false;
                this.abortController = null;
            }
        }
        renderBatch(data) {
            if (this.resetting) return;
            const fragment = document.createDocumentFragment();
            data.forEach(item => {
                const el = document.createElement("div");
                el.className = "scroll-item";
                if (this.renderType === "bar") {
                    el.innerHTML = `\n                        <div style="width:100%">\n                            <div class="d-flex justify-content-between small font-weight-bold mb-1">\n                                <span class="text-truncate text-dark" style="max-width: 70%;" title="${escapeHtml(item.nombre || "S/N")}">${escapeHtml(item.nombre || "S/N")}</span>\n                                <span class="text-primary">${item.pct_display || 0}% (${item.cantidad || 0})</span>\n                            </div>\n                            <div class="progress mb-1" style="height: 6px; background-color: #edf0f2;">\n                                <div class="progress-bar ${this.getColor()}" style="width: ${item.pct || 0}%"></div>\n                            </div>\n                            <div class="d-flex justify-content-between text-muted" style="font-size: 0.65rem;">\n                                <span><i class="fas fa-mars"></i> ${item.m || 0} <i class="fas fa-venus"></i> ${item.f || 0}</span>\n                                <span>F:${item.fijos || 0} C:${item.contratados || 0}</span>\n                            </div>\n                        </div>`;
                } else if (this.renderType === "year") {
                    el.innerHTML = `\n                        <div class="d-flex justify-content-between align-items-center w-100">\n                            <span class="text-gray-700 font-weight-bold">Año ${escapeHtml(item.anio || "-")}</span>\n                            <span class="badge badge-light border text-primary font-weight-bolder px-2 py-1 shadow-sm">${item.cantidad || 0}</span>\n                        </div>`;
                } else {
                    el.innerHTML = `\n                        <div class="d-flex justify-content-between align-items-center w-100">\n                            <span class="text-truncate text-gray-700" style="max-width: 85%;" title="${escapeHtml(item.nombre || "S/N")}">${escapeHtml(item.nombre || "S/N")}</span>\n                            <span class="badge badge-primary badge-pill shadow-sm" style="font-size:0.7rem;">${item.cantidad || 0}</span>\n                        </div>`;
                }
                fragment.appendChild(el);
            });
            this.container.appendChild(fragment);
        }
        getColor() {
            const colors = [ "bg-primary", "bg-info", "bg-success", "bg-warning", "bg-danger" ];
            return colors[Math.floor(Math.random() * colors.length)];
        }
        reset() {
            if (this.container) {
                this.container.innerHTML = "";
            }
            this.resetting = true;
            if (this.abortController) {
                this.abortController.abort();
                this.abortController = null;
            }
            this.page = 1;
            this.hasMore = true;
            this.loading = false;
            this.resetting = false;
            this.loadMore();
        }
        destroy() {
            if (this.container && this.scrollHandler) {
                this.container.removeEventListener("scroll", this.scrollHandler);
            }
        }
    }
    function escapeHtml(str) {
        if (!str) return "";
        return str.replace(/[&<>]/g, function(m) {
            if (m === "&") return "&amp;";
            if (m === "<") return "&lt;";
            if (m === ">") return "&gt;";
            return m;
        }).replace(/[\uD800-\uDBFF][\uDC00-\uDFFF]/g, function(c) {
            return c;
        });
    }
    function resetListByContainerId(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;
        const list = window._infiniteLists.find(l => l.container === container);
        if (list) list.reset();
    }
    window.switchTab = function(tabId, btn) {
        let card = btn.closest(".card");
        if (!card) return;
        card.querySelectorAll(".tab-pane").forEach(el => el.style.display = "none");
        card.querySelectorAll(".btn-pill-modern").forEach(el => el.classList.remove("active"));
        const target = document.getElementById(tabId);
        if (!target) return;
        target.style.display = "block";
        btn.classList.add("active");
        const mapping = {
            "tab-cl-grado": "container-grados",
            "tab-cl-cargo": "container-cargos",
            "tab-cl-func": "container-funciones",
            "tab-ubi-fisica": "container-ubicaciones",
            "tab-ubi-electoral": "container-centros",
            "tab-ubi-direccion": "container-direcciones"
        };
        let containerId = mapping[tabId];
        if (!containerId) {
            const scrollContainer = target.querySelector(".infinite-scroll-container");
            if (scrollContainer) containerId = scrollContainer.id;
        }
        if (containerId) {
            resetListByContainerId(containerId);
        }
    };
    function getJsonData(id) {
        const el = document.getElementById(id);
        if (el) {
            try {
                return JSON.parse(el.textContent);
            } catch (e) {
                console.error("Error parsing JSON for", id, e);
                return null;
            }
        }
        return null;
    }
    function createChart(labels, series) {
        const chartElement = document.getElementById("historical-chart");
        if (!chartElement) return null;
        if (historicalChartInstance) {
            historicalChartInstance.destroy();
            historicalChartInstance = null;
        }
        chartElement.innerHTML = "";
        const options = {
            chart: {
                type: "line",
                height: 350,
                background: "transparent",
                toolbar: {
                    show: false
                },
                zoom: {
                    enabled: false
                },
                pan: {
                    enabled: false
                },
                animations: {
                    enabled: !(window.Apex && window.Apex.chart && window.Apex.chart.animations && window.Apex.chart.animations.enabled === false),
                    easing: "easeinout",
                    speed: 800,
                    animateGradually: {
                        enabled: true,
                        delay: 150
                    }
                }
            },
            stroke: {
                curve: "smooth",
                width: 3
            },
            fill: {
                type: "gradient",
                gradient: {
                    shade: "dark",
                    shadeIntensity: .5,
                    opacityFrom: .4,
                    opacityTo: .1,
                    stops: [ 0, 100 ]
                }
            },
            markers: {
                size: 4,
                strokeWidth: 2,
                hover: {
                    size: 7
                }
            },
            grid: {
                borderColor: "rgba(0,0,0,0.05)",
                strokeDashArray: 5,
                xaxis: {
                    lines: {
                        show: true
                    }
                },
                yaxis: {
                    lines: {
                        show: true
                    }
                }
            },
            xaxis: {
                type: "category",
                categories: labels,
                labels: {
                    style: {
                        colors: "#5a5c69",
                        fontSize: "11px",
                        fontWeight: 500
                    },
                    rotate: -45,
                    hideOverlappingLabels: true
                },
                axisBorder: {
                    show: true,
                    color: "#e3e6f0"
                },
                axisTicks: {
                    show: true,
                    color: "#e3e6f0"
                }
            },
            yaxis: {
                title: {
                    text: "Cantidad de personas",
                    style: {
                        color: "#5a5c69",
                        fontSize: "12px"
                    }
                },
                labels: {
                    style: {
                        colors: "#5a5c69"
                    }
                }
            },
            tooltip: {
                shared: true,
                intersect: false,
                theme: "light",
                x: {
                    show: true
                },
                y: {
                    formatter: val => val + (val === 1 ? " persona" : " personas")
                }
            },
            legend: {
                position: "top",
                horizontalAlign: "center",
                labels: {
                    colors: "#4e73df"
                },
                markers: {
                    width: 12,
                    height: 12,
                    radius: 6
                },
                itemMargin: {
                    horizontal: 12,
                    vertical: 5
                }
            },
            colors: [ "#10b981", "#ef4444", "#f97316", "#a855f7" ]
        };
        const chart = new ApexCharts(chartElement, {
            ...options,
            series: series
        });
        chart.render();
        return chart;
    }
    function setupHistoricalChart() {
        anualLabels = getJsonData("labels-anual");
        anualIngresos = getJsonData("ingresos-anual");
        anualEgresos = getJsonData("egresos-anual");
        anualJubilados = getJsonData("jubilados-anual");
        anualFallecidos = getJsonData("fallecidos-anual");
        mensualLabels = getJsonData("labels-mensual");
        mensualIngresos = getJsonData("ingresos-mensual");
        mensualEgresos = getJsonData("egresos-mensual");
        mensualJubilados = getJsonData("jubilados-mensual");
        mensualFallecidos = getJsonData("fallecidos-mensual");
        if (!anualLabels || !mensualLabels) {
            return;
        }
        const initialSeries = [ {
            name: "Ingresos",
            data: anualIngresos
        }, {
            name: "Egresos",
            data: anualEgresos
        }, {
            name: "Jubilados",
            data: anualJubilados
        }, {
            name: "Fallecidos",
            data: anualFallecidos
        } ];
        historicalChartInstance = createChart(anualLabels, initialSeries);
        console.log("Gráfica histórica creada");
        const container = document.querySelector(".card-header-modern.bg-light.d-flex");
        if (!container) {
            console.error("Contenedor de botones no encontrado");
            return;
        }
        const oldBtns = container.querySelectorAll(".btn-group");
        oldBtns.forEach(btn => btn.remove());
        const btnGroup = document.createElement("div");
        btnGroup.className = "btn-group btn-group-sm";
        btnGroup.setAttribute("role", "group");
        const btnAnual = document.createElement("button");
        btnAnual.type = "button";
        btnAnual.className = "btn btn-outline-primary active";
        btnAnual.id = "btnAnual";
        btnAnual.textContent = "Anual";
        btnAnual.addEventListener("click", () => {
            if (btnAnual.disabled) return;
            btnAnual.disabled = true;
            setTimeout(() => {
                btnAnual.disabled = false;
            }, 500);
            const series = [ {
                name: "Ingresos",
                data: anualIngresos
            }, {
                name: "Egresos",
                data: anualEgresos
            }, {
                name: "Jubilados",
                data: anualJubilados
            }, {
                name: "Fallecidos",
                data: anualFallecidos
            } ];
            historicalChartInstance = createChart(anualLabels, series);
            btnAnual.classList.add("active");
            btnMensual.classList.remove("active");
        });
        const btnMensual = document.createElement("button");
        btnMensual.type = "button";
        btnMensual.className = "btn btn-outline-primary";
        btnMensual.id = "btnMensual";
        btnMensual.textContent = "Mensual";
        btnMensual.addEventListener("click", () => {
            if (btnMensual.disabled) return;
            btnMensual.disabled = true;
            setTimeout(() => {
                btnMensual.disabled = false;
            }, 500);
            const series = [ {
                name: "Ingresos",
                data: mensualIngresos
            }, {
                name: "Egresos",
                data: mensualEgresos
            }, {
                name: "Jubilados",
                data: mensualJubilados
            }, {
                name: "Fallecidos",
                data: mensualFallecidos
            } ];
            historicalChartInstance = createChart(mensualLabels, series);
            btnMensual.classList.add("active");
            btnAnual.classList.remove("active");
        });
        btnGroup.appendChild(btnAnual);
        btnGroup.appendChild(btnMensual);
        container.appendChild(btnGroup);
        console.log("Botones creados desde cero y configurados");
    }
    function initReportes() {
        if (reportesInitialized) return;
        reportesInitialized = true;
        if (typeof Chart === "undefined") {
            console.warn("Chart.js no cargado, reintentando...");
            reportesInitialized = false;
            setTimeout(initReportes, 150);
            return;
        }
        console.log("Iniciando reportes móviles");
        new InfiniteList("container-cargos", "cargos", "bar");
        new InfiniteList("container-grados", "grados", "bar");
        new InfiniteList("container-funciones", "funciones", "bar");
        new InfiniteList("container-ubicaciones", "ubicaciones", "normal");
        new InfiniteList("container-centros", "centros", "normal");
        new InfiniteList("container-direcciones", "direcciones", "normal");
        new InfiniteList("container-anios-ing", "anios_ingreso", "year");
        new InfiniteList("container-anios-egr", "anios_egreso", "year");
        new InfiniteList("container-anios-jub", "anios_jub", "year");
        document.querySelectorAll(".rep-local-filter").forEach(input => {
            input.addEventListener("input", function() {
                const containerId = this.getAttribute("data-container");
                const container = document.getElementById(containerId);
                if (!container) return;
                const q = (this.value || "").trim().toLowerCase();
                container.querySelectorAll(".scroll-item").forEach(item => {
                    const txt = (item.textContent || "").toLowerCase();
                    item.style.display = !q || txt.includes(q) ? "" : "none";
                });
            });
        });
        if (window.jQuery) {
            const $carousel = $("#totalesCarousel");
            const $dots = $(".carousel-dot");
            const $btnTexto = $("#verOtrosTexto");
            $("#verOtros").off("click").on("click", function(e) {
                e.preventDefault();
                $carousel.carousel("next");
            });
            $(".carousel-dot").off("click").on("click", function(e) {
                e.preventDefault();
                const slideTo = parseInt($(this).data("slide-to"));
                if (!isNaN(slideTo)) {
                    $carousel.carousel(slideTo);
                }
            });
            $carousel.off("slide.bs.carousel").on("slide.bs.carousel", function(e) {
                const targetIndex = e.to;
                $dots.removeClass("active");
                $dots.filter('[data-slide-to="' + targetIndex + '"]').addClass("active");
                if ($btnTexto.length) {
                    if (targetIndex === 0) {
                        $btnTexto.text("Siguiente Vista");
                    } else {
                        $btnTexto.text("Vista Principal");
                    }
                }
            });
        }
        const ctx = document.getElementById("myPieChart");
        const labelScript = document.getElementById("chart-labels");
        const dataScript = document.getElementById("chart-data");
        if (ctx && labelScript && dataScript) {
            if (window.myPieChartInstance) window.myPieChartInstance.destroy();
            const chartLabels = JSON.parse(labelScript.textContent);
            const chartData = JSON.parse(dataScript.textContent);
            window.myPieChartInstance = new Chart(ctx.getContext("2d"), {
                type: "doughnut",
                data: {
                    labels: chartLabels,
                    datasets: [ {
                        data: chartData,
                        backgroundColor: [ "#4e73df", "#1cc88a", "#36b9cc" ],
                        hoverBackgroundColor: [ "#2e59d9", "#17a673", "#2c9faf" ],
                        hoverBorderColor: "rgba(234, 236, 244, 1)",
                        borderWidth: 5,
                        borderColor: "#ffffff"
                    } ]
                },
                options: {
                    maintainAspectRatio: false,
                    cutoutPercentage: 75,
                    animation: {
                        animateScale: true,
                        animateRotate: true
                    },
                    legend: {
                        position: "bottom",
                        labels: {
                            usePointStyle: true,
                            padding: 20,
                            fontFamily: "'Nunito', sans-serif",
                            fontSize: 11
                        }
                    },
                    tooltips: {
                        backgroundColor: "rgba(255,255,255, 0.95)",
                        bodyFontColor: "#858796",
                        titleFontColor: "#6e707e",
                        borderColor: "#dddfeb",
                        borderWidth: 1,
                        xPadding: 15,
                        yPadding: 15,
                        displayColors: true,
                        caretPadding: 10,
                        callbacks: {
                            label: function(tooltipItem, data) {
                                return data.labels[tooltipItem.index] + ": " + data.datasets[0].data[tooltipItem.index];
                            },
                            afterBody: function(tooltipItems, data) {
                                if (typeof window.depData !== "undefined") {
                                    const info = window.depData[tooltipItems[0].index];
                                    if (info) {
                                        return [ ``, `Obreros: ${info.obreros}`, `Empleados: ${info.empleados}`, `Alto Nivel: ${info.alto_nivel}`, `----------------`, `Fijos: ${info.fijos}`, `Contratados: ${info.contratados}` ];
                                    }
                                }
                                return [];
                            }
                        }
                    }
                }
            });
        }
        const chartElement = document.getElementById("historical-chart");
        if (chartElement) {
            if (typeof ApexCharts !== "undefined") {
                setupHistoricalChart();
            } else {
                setTimeout(setupHistoricalChart, 200);
            }
        }
    }
    let inlineMap = null;
    let currentMarker = null;
    let currentTileLayer = null;
    let currentGeocodeController = null;
    let userLocation = null;
    let geolocationRequested = false;
    function getNominatimUserAgent() {
        let userAgent = window.NOMINATIM_USER_AGENT;
        if (!userAgent) {
            userAgent = "SistemaASIC/1.0 (soporte@localhost)";
        }
        return userAgent;
    }
    function getDefaultCountry() {
        let country = window.DEFAULT_COUNTRY;
        if (!country) {
            country = "Venezuela";
        }
        return country;
    }
    function solicitarGeolocalizacion() {
        if (!navigator.geolocation) return;
        if (geolocationRequested) return;
        geolocationRequested = true;
        navigator.geolocation.getCurrentPosition(position => {
            userLocation = {
                lat: position.coords.latitude,
                lon: position.coords.longitude
            };
        }, error => {
            userLocation = null;
            geolocationRequested = false;
        }, {
            enableHighAccuracy: true,
            timeout: 1e4,
            maximumAge: 6e4
        });
    }
    function parseAddress(direccion, pais) {
        let partes = direccion.split(",").map(p => p.trim()).filter(p => p && p !== pais);
        let calle = partes.length > 0 ? partes[0] : "";
        let ciudad = partes.length > 1 ? partes[1] : partes[0] || "";
        let estado = partes.length > 2 ? partes[2] : partes.length === 2 ? partes[1] : "";
        if (partes.length >= 3) {
            ciudad = partes[1];
            estado = partes[2];
        } else if (partes.length === 2) {
            ciudad = partes[0];
            estado = partes[1];
        }
        return {
            calle: calle,
            ciudad: ciudad,
            estado: estado
        };
    }
    function getPlaceTypeScore(place) {
        const type = (place.type || place.osm_type || "").toLowerCase();
        if (type.includes("house") || type.includes("building")) return 100;
        if (type.includes("road") || type.includes("street")) return 90;
        if (type.includes("residential")) return 85;
        if (type.includes("suburb")) return 80;
        if (type.includes("village")) return 75;
        if (type.includes("town")) return 70;
        if (type.includes("city")) return 65;
        if (type.includes("state") || type.includes("region")) return 30;
        return 0;
    }
    function buscarEnNominatim(query, limit = 10, intento = 1) {
        if (currentGeocodeController) currentGeocodeController.abort();
        currentGeocodeController = new AbortController;
        const signal = currentGeocodeController.signal;
        const bbox = "-73.5,0.5,-59.5,12.5";
        let url = `/api/nominatim-proxy/?q=${encodeURIComponent(query)}&countrycodes=ve&limit=${limit}&addressdetails=1&viewbox=${bbox}&bounded=1&user_agent=${encodeURIComponent(getNominatimUserAgent())}`;
        if (userLocation && userLocation.lat && userLocation.lon) {
            url += `&lat=${userLocation.lat}&lon=${userLocation.lon}&near=1`;
        }
        return fetch(url, {
            signal: signal
        }).then(response => {
            if (!response.ok) {
                if (response.status === 429 && intento < 3) {
                    return new Promise(resolve => setTimeout(() => resolve(buscarEnNominatim(query, limit, intento + 1)), 2e3 * intento));
                }
                throw new Error(`HTTP ${response.status}`);
            }
            return response.json();
        }).catch(error => {
            if (error.name === "AbortError") return Promise.reject(error);
            if (intento < 3) {
                return new Promise(resolve => setTimeout(() => resolve(buscarEnNominatim(query, limit, intento + 1)), 2e3));
            }
            return [];
        });
    }
    function mostrarMapa(direccionRaw) {
        if (currentGeocodeController) currentGeocodeController.abort();
        let direccion = direccionRaw.replace(/\n/g, ",").replace(/\r/g, "");
        direccion = direccion.replace(/,\s*$/, "").replace(/\s+/g, " ").trim();
        if (!direccion) {
            alert("No hay dirección válida.");
            return;
        }
        solicitarGeolocalizacion();
        initInlineMap();
        if (currentMarker) inlineMap.removeLayer(currentMarker);
        const spinner = mostrarSpinner();
        const minDelay = new Promise(resolve => setTimeout(resolve, 2500));
        const pais = getDefaultCountry();
        const {calle: calle, ciudad: ciudad, estado: estado} = parseAddress(direccion, pais);
        const variantes = [];
        if (calle && ciudad && estado) variantes.push(`${calle}, ${ciudad}, ${estado}, ${pais}`);
        if (calle && ciudad) variantes.push(`${calle}, ${ciudad}, ${pais}`);
        if (calle && ciudad) variantes.push(`${calle}, ${ciudad}`);
        if (calle && estado) variantes.push(`${calle}, ${estado}, ${pais}`);
        if (ciudad && estado) variantes.push(`${ciudad}, ${estado}, ${pais}`);
        if (ciudad) variantes.push(`${ciudad}, ${pais}`);
        if (ciudad) variantes.push(ciudad);
        if (estado) variantes.push(`${estado}, ${pais}`);
        variantes.push(direccion);
        variantes.push(direccion + ", " + pais);
        const queries = [ ...new Set(variantes.filter(q => q && q.length > 0)) ];
        let bestResult = null;
        const searchSequential = async idx => {
            if (idx >= queries.length) return null;
            const q = queries[idx];
            try {
                const data = await buscarEnNominatim(q, 10);
                if (data && data.length) {
                    const sorted = [ ...data ].sort((a, b) => getPlaceTypeScore(b) - getPlaceTypeScore(a));
                    return sorted[0];
                }
            } catch (err) {
                if (err.name === "AbortError") throw err;
            }
            return searchSequential(idx + 1);
        };
        searchSequential(0).then(res => Promise.all([ Promise.resolve(res), minDelay ])).then(([res]) => {
            ocultarSpinner(spinner);
            if (res) {
                const lat = parseFloat(res.lat);
                const lon = parseFloat(res.lon);
                inlineMap.setView([ lat, lon ], 18);
                currentMarker = L.marker([ lat, lon ]).addTo(inlineMap);
                let popupText = `<strong>${escapeHtml(direccion)}</strong><br>${escapeHtml(res.display_name)}`;
                if (userLocation) {
                    popupText += `<br><small>Búsqueda mejorada con tu ubicación</small>`;
                }
                currentMarker.bindPopup(popupText).openPopup();
                currentMarker.on("popupclose", function() {
                    if (currentMarker) inlineMap.removeLayer(currentMarker);
                    currentMarker = null;
                });
            } else {
                inlineMap.setView([ 9.4, -66.8 ], 7);
                alert(`No se encontró una ubicación precisa para:\n"${direccion}"\nIntente con más detalles (número, ciudad).`);
            }
        }).catch(err => {
            if (err.name === "AbortError") {
                ocultarSpinner(spinner);
                return;
            }
            ocultarSpinner(spinner);
            alert("Error al conectar con el servicio de mapas.");
            inlineMap.setView([ 9.4, -66.8 ], 7);
        });
    }
    function mostrarSpinner() {
        const mapDiv = document.getElementById("inlineMap");
        if (!mapDiv) return null;
        const existing = mapDiv.querySelector(".map-loading");
        if (existing) existing.remove();
        const loadingDiv = document.createElement("div");
        loadingDiv.className = "map-loading";
        loadingDiv.innerHTML = '<div class="pulse-loader"></div><span>Encontrando ubicación...</span>';
        mapDiv.style.position = "relative";
        mapDiv.appendChild(loadingDiv);
        return loadingDiv;
    }
    function ocultarSpinner(spinner) {
        if (spinner && spinner.parentNode) spinner.remove();
    }
    function ocultarMapa() {
        const mapEl = document.getElementById("inlineMap");
        const colMapa = mapEl ? mapEl.closest('[class*="col-"]') : null;
        if (!colMapa || colMapa.style.display === "none") return;
        colMapa.style.display = "none";
        const tarjeta = document.getElementById("card-ubicaciones");
        const colLista = tarjeta ? tarjeta.closest('[class*="col-"]') : null;
        if (colLista) colLista.classList.remove("col-xl-4", "col-lg-4");
        if (colLista) colLista.classList.add("col-12");
        document.querySelectorAll(".btn-ubicar-mapa").forEach(b => b.remove());
    }
    function mapaDisponible() {
        const mapEl = document.getElementById("inlineMap");
        const columna = mapEl && mapEl.closest('[class*="col-"]');
        return Boolean(mapEl) && (!columna || columna.style.display !== "none");
    }
    let _promesaLeaflet = null;
    function asegurarLeafletCargado() {
        if (typeof L !== "undefined") return Promise.resolve(true);
        if (_promesaLeaflet) return _promesaLeaflet;
        const libs = window.ASIC_LIBRERIAS || {};
        if (!libs.leaflet) return Promise.resolve(false);
        if (libs.leaflet_css && !document.querySelector("link[data-asic-leaflet]")) {
            const link = document.createElement("link");
            link.rel = "stylesheet";
            link.href = libs.leaflet_css;
            link.setAttribute("data-asic-leaflet", "1");
            document.head.appendChild(link);
        }
        _promesaLeaflet = (typeof window.cargarLibreria === "function" ? window.cargarLibreria(libs.leaflet) : new Promise((res, rej) => {
            const s = document.createElement("script");
            s.src = libs.leaflet;
            s.onload = res;
            s.onerror = rej;
            document.head.appendChild(s);
        })).then(() => typeof L !== "undefined").catch(() => false);
        return _promesaLeaflet;
    }
    function initInlineMap() {
        if (inlineMap) {
            setTimeout(() => {
                if (inlineMap) inlineMap.invalidateSize();
            }, 150);
            return Promise.resolve(true);
        }
        const mapEl = document.getElementById("inlineMap");
        if (!mapEl) return Promise.resolve(false);
        if (!navigator.onLine) {
            ocultarMapa();
            return Promise.resolve(false);
        }
        return asegurarLeafletCargado().then(ok => {
            if (!ok || inlineMap || typeof L === "undefined") return false;
            window.addEventListener("offline", ocultarMapa);
            inlineMap = L.map("inlineMap", {
                scrollWheelZoom: false
            }).setView([ 7.6, -66.1 ], 6);
            currentTileLayer = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
                attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
                referrerPolicy: "no-referrer-when-downgrade",
                crossOrigin: true
            }).addTo(inlineMap);
            currentTileLayer.on("tileerror", function() {
                if (currentTileLayer) inlineMap.removeLayer(currentTileLayer);
                currentTileLayer = L.tileLayer("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png", {
                    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a> &copy; <a href="https://carto.com/">CARTO</a>',
                    referrerPolicy: "no-referrer-when-downgrade"
                }).addTo(inlineMap);
                currentTileLayer.on("tileerror", ocultarMapa);
            });
            setTimeout(() => {
                if (inlineMap) inlineMap.invalidateSize();
            }, 500);
            return true;
        });
    }
    function programarCargaMapa() {
        const mapEl = document.getElementById("inlineMap");
        if (!mapEl) return;
        if (!navigator.onLine) {
            ocultarMapa();
            return;
        }
        if (typeof IntersectionObserver !== "undefined") {
            const io = new IntersectionObserver(entries => {
                if (entries.some(e => e.isIntersecting)) {
                    io.disconnect();
                    initInlineMap();
                }
            }, {
                rootMargin: "200px"
            });
            io.observe(mapEl);
        } else {
            initInlineMap();
        }
    }
    function agregarBotonesUbicar(containerId) {
        const container = document.getElementById(containerId);
        if (!container || !mapaDisponible()) return;
        const posiblesItems = container.querySelectorAll("div, li, p, .item, .direccion-item, .ubicacion-item, .list-group-item, .card");
        posiblesItems.forEach(item => {
            if (item.querySelector(".btn-ubicar-mapa")) return;
            let direccion = null;
            const direccionElem = item.querySelector(".direccion-texto");
            if (direccionElem) direccion = direccionElem.innerText.trim();
            if (!direccion && item.hasAttribute("data-direccion")) direccion = item.getAttribute("data-direccion").trim();
            if (!direccion) {
                let texto = item.innerText.trim();
                if (texto.includes("\n")) texto = texto.split("\n")[0].trim();
                texto = texto.replace(/,\s*\d+$/, "").replace(/\s*\d+$/, "");
                if (texto.length > 5 && texto.length < 300 && !texto.match(/^\d+$/)) direccion = texto;
            }
            if (direccion) {
                direccion = direccion.replace(/\s+/g, " ").trim();
                if (direccion.length > 0) {
                    const btn = document.createElement("button");
                    btn.className = "btn btn-sm btn-outline-primary btn-ubicar-mapa mt-1 ml-2";
                    btn.innerHTML = '<i class="fas fa-map-marker-alt"></i> Ubicar';
                    btn.onclick = e => {
                        e.stopPropagation();
                        initInlineMap().then(ok => {
                            if (ok) mostrarMapa(direccion);
                        });
                    };
                    item.appendChild(btn);
                }
            }
        });
    }
    function observarContenedor(containerId) {
        const container = document.getElementById(containerId);
        if (!container) {
            setTimeout(() => observarContenedor(containerId), 1e3);
            return;
        }
        const observer = new MutationObserver(() => agregarBotonesUbicar(containerId));
        observer.observe(container, {
            childList: true,
            subtree: true
        });
        agregarBotonesUbicar(containerId);
    }
    function initMapAndToggles() {
        observarContenedor("container-ubicaciones");
        observarContenedor("container-centros");
        observarContenedor("container-direcciones");
        programarCargaMapa();
        const showTipoBtn = document.getElementById("showTipoBtn");
        const showClasificacionBtn = document.getElementById("showClasificacionBtn");
        const tipoContent = document.getElementById("tipoContent");
        const clasificacionContent = document.getElementById("clasificacionContent");
        if (showTipoBtn && showClasificacionBtn && tipoContent && clasificacionContent) {
            function showTipo() {
                tipoContent.classList.remove("hidden-content");
                clasificacionContent.classList.add("hidden-content");
                showTipoBtn.classList.add("active");
                showClasificacionBtn.classList.remove("active");
            }
            function showClasificacion() {
                tipoContent.classList.add("hidden-content");
                clasificacionContent.classList.remove("hidden-content");
                showClasificacionBtn.classList.add("active");
                showTipoBtn.classList.remove("active");
                if (typeof window.initClasificacionLists === "undefined") {
                    window.initClasificacionLists = true;
                    new InfiniteList("container-grados", "grados", "bar");
                    new InfiniteList("container-cargos", "cargos", "bar");
                    new InfiniteList("container-funciones", "funciones", "bar");
                }
                const activePane = clasificacionContent.querySelector('.tab-pane[style*="display: block"]');
                if (activePane) {
                    const scrollContainer = activePane.querySelector(".infinite-scroll-container");
                    if (scrollContainer && scrollContainer.id) resetListByContainerId(scrollContainer.id);
                }
            }
            showTipoBtn.addEventListener("click", showTipo);
            showClasificacionBtn.addEventListener("click", showClasificacion);
        }
    }
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", () => {
            initReportes();
            initMapAndToggles();
        });
    } else {
        initReportes();
        initMapAndToggles();
    }
})();

window.activarSubTabExplorador = function(paneId, btn) {
    document.querySelectorAll(".rep-pill-tab").forEach(b => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    document.querySelectorAll(".rep-explorer-pane").forEach(p => p.classList.remove("active"));
    const pane = document.getElementById(paneId);
    if (pane) {
        pane.classList.add("active");
        const scrollContainer = pane.querySelector(".infinite-scroll-container");
        if (scrollContainer && scrollContainer.children.length === 0) {
            const list = (window._infiniteLists || []).find(l => l.container === scrollContainer);
            if (list) list.reset();
        }
    }
};

window.activarHistTab = function(paneId, btn) {
    document.querySelectorAll(".rep-sub-btn").forEach(b => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    document.querySelectorAll(".rep-hist-subpane").forEach(p => p.classList.remove("active"));
    const pane = document.getElementById(paneId);
    if (pane) {
        pane.classList.add("active");
        const scrollContainer = pane.querySelector(".infinite-scroll-container");
        if (scrollContainer && scrollContainer.children.length === 0) {
            const list = (window._infiniteLists || []).find(l => l.container === scrollContainer);
            if (list) list.reset();
        }
    }
};

function setModoReporteMobile(modo) {
    const modosValidos = [ "detallada", "resumen", "graficos", "explorador" ];
    const modoFinal = modosValidos.includes(modo) ? modo : "detallada";
    const mapaBotones = {
        detallada: document.getElementById("btnModoDetalladaMobile"),
        resumen: document.getElementById("btnModoResumenMobile"),
        graficos: document.getElementById("btnModoGraficosMobile"),
        explorador: document.getElementById("btnModoExploradorMobile")
    };
    Object.keys(mapaBotones).forEach(k => {
        if (mapaBotones[k]) {
            mapaBotones[k].classList.toggle("active", k === modoFinal);
        }
    });
    document.querySelectorAll(".rep-section[data-rep-section]").forEach(sec => {
        const secKey = sec.getAttribute("data-rep-section");
        if (modoFinal === "detallada" || secKey === modoFinal) {
            sec.classList.remove("d-none");
        } else {
            sec.classList.add("d-none");
        }
    });
    try {
        localStorage.setItem("reportes_mobile_view_mode", modoFinal);
    } catch (e) {}
    setTimeout(() => {
        window.dispatchEvent(new Event("resize"));
        window.dispatchEvent(new Event("scroll"));
    }, 120);
}

document.addEventListener("DOMContentLoaded", () => {
    let modoInicial = "detallada";
    try {
        const saved = localStorage.getItem("reportes_mobile_view_mode");
        if ([ "detallada", "resumen", "graficos", "explorador" ].includes(saved)) {
            modoInicial = saved;
        }
    } catch (e) {}
    setModoReporteMobile(modoInicial);
});

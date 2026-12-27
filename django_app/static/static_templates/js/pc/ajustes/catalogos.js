function escaparHtmlCatalogo(texto) {
  return String(texto ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function arrancarAdminSistema() {
  if (!document.getElementById('card-grado')) return;

  const prepararMermaid = () => cargarLibreria(window.ASIC_LIBRERIAS.mermaid).then(() => {
    mermaid.initialize({
      startOnLoad: false,
      theme: 'base',
      themeVariables: { primaryColor: '#0d6efd', edgeLabelBackground: '#ffffff', tertiaryColor: '#fff' },
      securityLevel: 'strict',
      flowchart: {
        curve: 'linear',
        htmlLabels: false,
        useMaxWidth: false
      },
      maxTextSize: 250000
    });
  });

  const params = new URLSearchParams(window.location.search);
  if (params.get('accion') === 'editar') {
      const el = document.getElementById(`card-${params.get('modelo')}`);
      if(el) {
          setTimeout(() => {
              el.scrollIntoView({ behavior: 'smooth', block: 'center' });
              el.style.transform = "scale(1.02)"; el.classList.add('border-primary');
              setTimeout(() => { el.style.transform = "scale(1)"; el.classList.remove('border-primary'); }, 1000);
          }, 300);
      }
  }

  const updatePickerState = (selectElement, pickerContainerSelector) => {
    if (!selectElement) return;
    const selectedIds = Array.from(selectElement.options).filter(opt => opt.selected).map(opt => opt.value);
    const container = document.querySelector(pickerContainerSelector);
    if (!container) return;

    const chipContainer = selectElement.id === 'cargo-grado-select' ? document.getElementById('cargo-selected-grados') : document.getElementById('funcion-selected-cargos');
    const placeholder = chipContainer?.querySelector('.placeholder-text');
    if(placeholder) placeholder.style.display = selectedIds.length > 0 ? 'none' : 'block';

    container.querySelectorAll('button[data-id]').forEach(btn => {
      if (selectedIds.includes(btn.dataset.id)) btn.classList.add('item-ya-seleccionado');
      else btn.classList.remove('item-ya-seleccionado');
    });
  };

  const createChip = (id, label, onRemove) => {
    const span = document.createElement('span');
    span.className = 'chip d-inline-flex align-items-center me-1 mb-1';
    span.dataset.id = id;
    const textSpan = document.createElement('span');
    textSpan.className = 'me-2 text-truncate';
    textSpan.style.maxWidth = '150px';
    textSpan.textContent = label;
    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'btn-close btn-close-dark';
    closeBtn.style.width = '0.5em';
    closeBtn.style.height = '0.5em';
    closeBtn.title = 'Quitar este elemento';
    closeBtn.addEventListener('click', onRemove);
    span.appendChild(textSpan);
    span.appendChild(closeBtn);
    return span;
  };

  const addOption = (select, id, label) => {
    if (!select) return;
    if (![...select.options].some(o => o.value === String(id))) select.appendChild(new Option(label, id, true, true));
    else [...select.options].find(o => o.value === String(id)).selected = true;
  };

  const removeOption = (select, id) => {
    if (!select) return;
    const opt = [...select.options].find(o => o.value === String(id));
    if (opt) { opt.selected = false; select.removeChild(opt); }
  };

  const cargoSelect = document.getElementById('cargo-grado-select');
  const cargoChips = document.getElementById('cargo-selected-grados');
  const cargoAddBtn = document.getElementById('cargo-add-grado-btn');
  const gradePicker = document.getElementById('grade-picker-cargo');

  const initCargoChips = () => {
    if (!cargoSelect || !cargoChips) return;
    cargoChips.querySelectorAll('.chip').forEach(c => c.remove());
    [...cargoSelect.options].forEach(opt => {
      if (opt.selected) {
          cargoChips.appendChild(createChip(opt.value, opt.text, () => {
            removeOption(cargoSelect, opt.value); cargoChips.querySelector(`[data-id="${opt.value}"]`)?.remove();
            updatePickerState(cargoSelect, '#grade-picker-cargo-list');
          }));
      }
    });
    updatePickerState(cargoSelect, '#grade-picker-cargo-list');
  };
  initCargoChips();

  cargoAddBtn?.addEventListener('click', () => {
    if (!gradePicker) return;
    updatePickerState(cargoSelect, '#grade-picker-cargo-list');
    gradePicker.style.top = `${cargoAddBtn.getBoundingClientRect().bottom + window.scrollY + 8}px`;
    gradePicker.style.left = `${cargoAddBtn.getBoundingClientRect().left + window.scrollX}px`;
    gradePicker.classList.remove('d-none');
  });

  document.getElementById('grade-picker-cargo-close')?.addEventListener('click', () => gradePicker.classList.add('d-none'));
  document.addEventListener('click', (e) => { if (gradePicker && !gradePicker.contains(e.target) && e.target !== cargoAddBtn) gradePicker.classList.add('d-none'); });

  document.getElementById('grade-picker-cargo-list')?.querySelectorAll('.picker-item').forEach(btn => {

    if(btn.dataset.listenerAdded) return; btn.dataset.listenerAdded = 'true';

    btn.addEventListener('click', () => {
      const id = btn.dataset.id; const name = btn.textContent.trim();
      addOption(cargoSelect, id, name);

      if (!cargoChips.querySelector(`[data-id="${id}"]`)) {
          cargoChips.appendChild(createChip(id, name, () => {
            removeOption(cargoSelect, id); cargoChips.querySelector(`[data-id="${id}"]`)?.remove();
            updatePickerState(cargoSelect, '#grade-picker-cargo-list');
          }));
      }
      updatePickerState(cargoSelect, '#grade-picker-cargo-list');
    });
  });

  const funcionModal = document.getElementById('funcion-picker-modal');
  const funcionSelect = document.getElementById('funcion-cargo-select');
  const funcionChips = document.getElementById('funcion-selected-cargos');
  const funcionCargos = document.getElementById('funcion-picker-cargos');

  const initFuncionChips = () => {
    if (!funcionSelect || !funcionChips) return;
    funcionChips.querySelectorAll('.chip').forEach(c => c.remove());
    [...funcionSelect.options].forEach(opt => {
      if (opt.selected) {
          funcionChips.appendChild(createChip(opt.value, opt.text, () => {
            removeOption(funcionSelect, opt.value); funcionChips.querySelector(`[data-id="${opt.value}"]`)?.remove();
            updatePickerState(funcionSelect, '#funcion-picker-cargos');
          }));
      }
    });
  };
  initFuncionChips();

  document.getElementById('funcion-add-cargo-btn')?.addEventListener('click', () => { if(funcionModal) funcionModal.classList.remove('d-none'); });
  document.getElementById('funcion-picker-close')?.addEventListener('click', () => funcionModal.classList.add('d-none'));

  document.getElementById('funcion-picker-grades')?.querySelectorAll('.fp-grade').forEach(gradeBtn => {
    if(gradeBtn.dataset.listenerAdded) return; gradeBtn.dataset.listenerAdded = 'true';

    gradeBtn.addEventListener('click', () => {
      document.querySelectorAll('.fp-grade').forEach(b => { b.classList.remove('btn-primary', 'text-white'); b.classList.add('btn-outline-secondary'); });
      gradeBtn.classList.remove('btn-outline-secondary'); gradeBtn.classList.add('btn-primary', 'text-white');
      if(funcionCargos) funcionCargos.innerHTML = '<div class="text-center p-3"><div class="spinner-border spinner-border-sm text-primary"></div></div>';

      if (window.ADMIN_SISTEMA_URLS) {
        fetch(window.ADMIN_SISTEMA_URLS.apiCargosPorGrado.replace('0', gradeBtn.dataset.id))
          .then(r => r.json())
          .then(data => {
             if(!funcionCargos) return;
             funcionCargos.innerHTML = '';
             if (!data.length) { funcionCargos.innerHTML = '<p class="text-muted small p-2">Sin cargos disponibles.</p>'; return; }

             data.forEach(cargo => {
               const btn = document.createElement('button');
               btn.className = 'list-btn btn btn-light btn-sm w-100 text-start mb-1 px-3 py-2 border';
               btn.textContent = cargo.nombre; btn.dataset.id = cargo.id;
               if ([...funcionSelect.options].some(o => o.value == cargo.id)) btn.classList.add('item-ya-seleccionado');

               btn.addEventListener('click', () => {
                  addOption(funcionSelect, cargo.id, cargo.nombre);

                  if (!funcionChips.querySelector(`[data-id="${cargo.id}"]`)) {
                      funcionChips.appendChild(createChip(cargo.id, cargo.nombre, () => {
                         removeOption(funcionSelect, cargo.id); funcionChips.querySelector(`[data-id="${cargo.id}"]`)?.remove();
                         btn.classList.remove('item-ya-seleccionado');
                      }));
                  }
                  btn.classList.add('item-ya-seleccionado');
               });
               funcionCargos.appendChild(btn);
             });
          });
      }
    });
  });

  const cargoForm = document.getElementById('cargo-form');
  if (cargoForm) {
      cargoForm.addEventListener('submit', function(e) {
          const selectedGrados = cargoSelect ? Array.from(cargoSelect.options).filter(o => o.selected) : [];
          if (selectedGrados.length === 0) {
              e.preventDefault();
              alert("Debe asociar el cargo a al menos un grado de instrucción.");
              if (cargoChips) {
                  cargoChips.classList.add('border-danger');
                  setTimeout(() => cargoChips.classList.remove('border-danger'), 2500);
              }
              if (cargoAddBtn) cargoAddBtn.click();
              return false;
          }
      });
  }

  const funcionForm = document.getElementById('funcion-form');
  if (funcionForm) {
      funcionForm.addEventListener('submit', function(e) {
          const selectedCargos = funcionSelect ? Array.from(funcionSelect.options).filter(o => o.selected) : [];
          if (selectedCargos.length === 0) {
              e.preventDefault();
              alert("Debe asociar la función a al menos un cargo.");
              if (funcionChips) {
                  funcionChips.classList.add('border-danger');
                  setTimeout(() => funcionChips.classList.remove('border-danger'), 2500);
              }
              const btnAddFunc = document.getElementById('funcion-add-cargo-btn');
              if (btnAddFunc) btnAddFunc.click();
              return false;
          }
      });
  }

  const diagramaModalEl = document.getElementById('diagramaModal');
  const diagramaModal = diagramaModalEl ? new bootstrap.Modal(diagramaModalEl) : null;
  const mermaidContainer = document.getElementById('mermaid-container');
  const scrollContainer = document.getElementById('diagrama-scroll-container');
  const loadingText = document.getElementById('diagrama-loading');
  const modalTitle = diagramaModalEl ? diagramaModalEl.querySelector('.modal-title') : null;

  let scale = 1; let panning = false; let pointX = 0, pointY = 0; let startX = 0, startY = 0;

  const setTransform = () => { if(mermaidContainer) mermaidContainer.style.transform = `translate(${pointX}px, ${pointY}px) scale(${scale})`; };

  if(scrollContainer) {
      scrollContainer.addEventListener('mousedown', (e) => {
          if (e.target.closest('.diagram-controls')) return; e.preventDefault();
          startX = e.clientX - pointX; startY = e.clientY - pointY; panning = true; scrollContainer.style.cursor = 'grabbing';
      });
      scrollContainer.addEventListener('mousemove', (e) => {
          if (!panning) return; e.preventDefault(); pointX = e.clientX - startX; pointY = e.clientY - startY; setTransform();
      });
  }
  document.addEventListener('mouseup', () => { panning = false; if(scrollContainer) scrollContainer.style.cursor = 'grab'; });

  if(document.getElementById('zoom-in')) document.getElementById('zoom-in').onclick = () => { scale += 0.2; setTransform(); };
  if(document.getElementById('zoom-out')) document.getElementById('zoom-out').onclick = () => { if (scale > 0.4) scale -= 0.2; setTransform(); };
  if(document.getElementById('zoom-reset')) document.getElementById('zoom-reset').onclick = () => { scale = 1; pointX = 0; pointY = 0; setTransform(); };
  if(document.getElementById('btn-fullscreen')) {
      document.getElementById('btn-fullscreen').onclick = () => {
          const elem = document.querySelector('.modal-content');
          if (!document.fullscreenElement) { if(elem?.requestFullscreen) elem.requestFullscreen(); }
          else { if(document.exitFullscreen) document.exitFullscreen(); }
      };
  }

  const renderDiagrama = async (graphDefinition) => {
      const element = document.getElementById('mermaid-container');
      if(!element) return;
      element.innerHTML = '<div class="text-center p-5"><div class="spinner-border text-primary"></div><p class="mt-2 text-muted small">Renderizando diagrama...</p></div>';
      const uniqueId = 'mermaid-graph-' + Date.now();
      try {
          const oldSvg = document.getElementById(uniqueId);
          if (oldSvg) oldSvg.remove();
          const { svg } = await prepararMermaid().then(() => mermaid.render(uniqueId, graphDefinition));
          element.innerHTML = svg;
          scale = 1; pointX = 0; pointY = 0; setTransform();
      } catch (error) {
          console.error("Error al renderizar Mermaid:", error, graphDefinition);
          element.innerHTML = '<div class="alert alert-warning m-5 shadow">Error al renderizar el gráfico estructural. Por favor intente nuevamente.</div>';
      }
  };

  const sanitizeMermaidText = (str, maxLineLen = 42) => {
      if (!str) return '';
      let clean = String(str)
        .replace(/["“”]/g, "'")
        .replace(/[\[\]<>]/g, '')
        .replace(/[\n\r]/g, ' ')
        .trim();

      const words = clean.split(' ');
      const lines = [];
      let currentLine = '';
      for (const w of words) {
        if ((currentLine + ' ' + w).trim().length > maxLineLen) {
          if (currentLine) lines.push(currentLine);
          currentLine = w;
        } else {
          currentLine = currentLine ? currentLine + ' ' + w : w;
        }
      }
      if (currentLine) lines.push(currentLine);
      return lines.join('\n');
  };

  document.getElementById('grado-list')?.addEventListener('click', (e) => {
    const btn = e.target.closest('.btn-diagrama');
    if (!btn || !diagramaModal) return;
    e.stopPropagation();
    if(mermaidContainer) mermaidContainer.innerHTML = '<div class="text-center p-5"><div class="spinner-border text-primary"></div><p class="mt-2 text-muted small">Cargando estructura...</p></div>';
    if(loadingText) loadingText.style.display = 'block';
    if(modalTitle) modalTitle.innerHTML = `<i class="fas fa-sitemap mr-2"></i> Estructura del Grado`;
    diagramaModal.show();

    if (window.ADMIN_SISTEMA_URLS) {
        const url = window.ADMIN_SISTEMA_URLS.apiArbolGrado.replace('/0/', '/' + btn.dataset.id + '/');
        fetch(url).then(r => r.json()).then(data => {
            if(loadingText) loadingText.style.display = 'none';
            let graph = 'graph LR\n';
            const rId = `G_${data.id}`;
            graph += `${rId}["${sanitizeMermaidText(data.nombre, 30)}"]\n style ${rId} fill:#0d6efd,color:#fff,stroke:#000,stroke-width:2px\n`;
            if (data.cargos && data.cargos.length > 0) {
                data.cargos.forEach((c, i) => {
                   const cId = `C_${data.id}_${i}`;
                   graph += `${rId} --> ${cId}["${sanitizeMermaidText(c.nombre, 35)}"]\n style ${cId} fill:#e9ecef,stroke:#333,stroke-width:1px\n`;
                   if (c.funciones && c.funciones.length > 0) {
                       c.funciones.forEach((f, j) => {
                           const fId = `F_${data.id}_${i}_${j}`;
                           graph += `${cId} --> ${fId}["${sanitizeMermaidText(f, 45)}"]\n style ${fId} fill:#fff,stroke:#666,stroke-dasharray: 5 5\n`;
                       });
                   } else {
                       const emptyFId = `EF_${data.id}_${i}`;
                       graph += `${cId} -.-> ${emptyFId}["Sin funciones asignadas"]\n style ${emptyFId} fill:#f8f9fa,stroke:#ccc,stroke-dasharray: 2 2\n`;
                   }
                });
            } else {
                graph += `${rId} -.-> Empty["Sin Cargos Asignados"]\n`;
            }
            renderDiagrama(graph);
          }).catch(err => {
              console.error("Error al cargar arbol del grado:", err);
              if(loadingText) loadingText.textContent = "Error de conexión.";
              if(mermaidContainer) mermaidContainer.innerHTML = '<div class="alert alert-danger m-4">Error al cargar la información del grado.</div>';
          });
    }
  });

  document.getElementById('btn-diagrama-general')?.addEventListener('click', () => {
    if(!diagramaModal) return;
    if(mermaidContainer) mermaidContainer.innerHTML = '<div class="text-center p-5"><div class="spinner-border text-primary"></div><p class="mt-2 text-muted small">Cargando mapa general...</p></div>';
    if(loadingText) loadingText.style.display = 'block';
    if(modalTitle) modalTitle.innerHTML = `<i class="fas fa-sitemap mr-2"></i> Mapa General del Hospital`;
    diagramaModal.show();

    if (window.ADMIN_SISTEMA_URLS) {
        fetch(window.ADMIN_SISTEMA_URLS.apiArbolCompleto).then(r => r.json()).then(data => {
            if(loadingText) loadingText.style.display = 'none';
            if (!data || !data.length) {
                if(mermaidContainer) mermaidContainer.innerHTML = '<p class="m-5 text-muted text-center">No hay registros estructurales para mostrar.</p>';
                return;
            }
            let graph = 'graph TD\n';
            graph += `ROOT["HOSPITAL ASIC"]\n style ROOT fill:#212529,color:#fff,stroke-width:3px,stroke:#000\n`;
            data.forEach((grado) => {
                const gId = `G_${grado.id}`;
                graph += `ROOT --> ${gId}["${sanitizeMermaidText(grado.nombre, 30)}"]\n style ${gId} fill:#0d6efd,color:#fff\n`;
                if (grado.cargos && grado.cargos.length > 0) {
                    grado.cargos.forEach((c, cIdx) => {
                        const cId = `G_${grado.id}_C_${cIdx}`;
                        graph += `${gId} --> ${cId}["${sanitizeMermaidText(c.nombre, 35)}"]\n style ${cId} fill:#e9ecef,stroke:#495057\n`;
                        if (c.funciones && c.funciones.length > 0) {
                            c.funciones.forEach((f, fIdx) => {
                                const fId = `G_${grado.id}_C_${cIdx}_F_${fIdx}`;
                                graph += `${cId} --> ${fId}["${sanitizeMermaidText(f, 45)}"]\n style ${fId} fill:#fff,stroke:#adb5bd,stroke-dasharray: 3 3\n`;
                            });
                        }
                    });
                }
            });
            renderDiagrama(graph);
          }).catch(err => {
              console.error("Error al cargar mapa general:", err);
              if(loadingText) loadingText.textContent = "Error al cargar mapa general.";
              if(mermaidContainer) mermaidContainer.innerHTML = '<div class="alert alert-danger m-4">Error al cargar el mapa general.</div>';
          });
    }
  });

  const cargarCargos = (gradoId) => {
      const cl = document.getElementById('cargo-list'); if(!cl) return;
      cl.innerHTML = '<div class="text-center p-4"><div class="spinner-border text-primary"></div></div>';
      if (window.ADMIN_SISTEMA_URLS) {
          const url = window.ADMIN_SISTEMA_URLS.apiCargosPorGrado.replace('/0/', '/' + gradoId + '/');
          fetch(url).then(r=>r.json()).then(d=>{
              cl.innerHTML = ''; const ul = document.createElement('div'); ul.className = 'list-group list-group-flush';
              if(!d.length) { cl.innerHTML='<div class="text-muted p-4 small text-center">Este grado no tiene cargos asociados.</div>'; return; }
              d.forEach(c => {
                 const li = document.createElement('div');
                 const nombreSeguro = escaparHtmlCatalogo(c.nombre);
                 li.className = 'list-group-item list-group-item-action d-flex justify-content-between align-items-center cargo-item py-3'; li.dataset.id = c.id;
                 li.innerHTML = `<span class="fw-medium search-text">${nombreSeguro}</span> <div class="btn-group"><a href="?modelo=cargo&accion=editar&id=${encodeURIComponent(c.id)}" class="btn btn-sm btn-light border text-warning" title="Editar este cargo"><i class="fas fa-pencil-alt"></i></a> <a data-post href="?modelo=cargo&accion=borrar&id=${encodeURIComponent(c.id)}" data-confirm="¿Deseas eliminar el cargo «${nombreSeguro}»?" class="btn btn-sm btn-light border text-danger" title="Eliminar este cargo"><i class="fas fa-trash"></i></a></div>`;
                 li.addEventListener('click', (e) => { if(e.target.closest('a')) return; ul.querySelectorAll('.cargo-item').forEach(x=>x.classList.remove('active')); li.classList.add('active'); cargarFunciones(c.id); });
                 ul.appendChild(li);
              });
              cl.appendChild(ul);
          });
      }
  };

  const cargarFunciones = (cargoId) => {
      const fl = document.getElementById('funcion-list'); if(!fl) return;
      fl.innerHTML = '<div class="text-center p-4"><div class="spinner-border text-primary"></div></div>';
      if (window.ADMIN_SISTEMA_URLS) {
          const url = window.ADMIN_SISTEMA_URLS.apiFuncionesPorCargo.replace('/0/', '/' + cargoId + '/');
          fetch(url).then(r=>r.json()).then(d=>{
              fl.innerHTML = ''; const ul = document.createElement('div'); ul.className = 'list-group list-group-flush';
              if(!d.length) { fl.innerHTML='<div class="text-muted p-4 small text-center">Sin funciones registradas.</div>'; return; }
              d.forEach(f => {
                  const li = document.createElement('div');
                  const descSegura = escaparHtmlCatalogo(f.descripcion);
                  li.className = 'list-group-item list-group-item-action d-flex justify-content-between align-items-center py-3';
                  li.innerHTML = `<span class="small search-text">${descSegura}</span> <div class="btn-group"><a href="?modelo=funcion&accion=editar&id=${encodeURIComponent(f.id)}" class="btn btn-sm btn-light border text-warning" title="Editar esta función"><i class="fas fa-pencil-alt"></i></a> <a data-post href="?modelo=funcion&accion=borrar&id=${encodeURIComponent(f.id)}" data-confirm="¿Deseas eliminar esta función específica?" class="btn btn-sm btn-light border text-danger" title="Eliminar esta función"><i class="fas fa-trash"></i></a></div>`;
                  ul.appendChild(li);
              });
              fl.appendChild(ul);
          });
      }
  };

  document.getElementById('grado-list')?.addEventListener('click', e => {
      if(e.target.closest('a') || e.target.closest('button')) return;
      const li = e.target.closest('.grado-item');
      if(li){ document.querySelectorAll('.grado-item').forEach(x=>x.classList.remove('active')); li.classList.add('active'); cargarCargos(li.dataset.id); }
  });

  const applySmartSearch = (inputId, containerId) => {
      const input = document.getElementById(inputId); const container = document.getElementById(containerId);
      if(!input || !container) return;
      if(input.dataset.listenerAdded) return; input.dataset.listenerAdded = 'true';
      input.addEventListener('input', (e) => {
          const term = e.target.value.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
          const items = Array.from(container.querySelectorAll('.list-group-item'));
          if(term === '') { items.forEach(item => item.style.display = ''); return; }
          items.forEach(item => {
              const textElement = item.querySelector('.search-text') || item;
              const text = textElement.textContent.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
              let score = 0; if (text.startsWith(term)) score = 2; else if (text.includes(term)) score = 1;
              item.dataset.searchScore = score; item.style.display = score > 0 ? '' : 'none';
          });
          items.sort((a, b) => b.dataset.searchScore - a.dataset.searchScore);
          items.forEach(item => container.querySelector('.list-group')?.appendChild(item) || container.appendChild(item));
      });
  };

  applySmartSearch('search-grado', 'grado-list'); applySmartSearch('search-cargo', 'cargo-list'); applySmartSearch('search-funcion', 'funcion-list');

  const toasts = document.querySelectorAll('.toast');
  if(toasts.length > 0 && typeof bootstrap !== 'undefined') { [].slice.call(toasts).map(t => new bootstrap.Toast(t).show()); }
}

if (!window.adminSistemaEscuchando) {
    document.addEventListener('DOMContentLoaded', arrancarAdminSistema);
    document.addEventListener('ajaxContentLoaded', arrancarAdminSistema);
    window.adminSistemaEscuchando = true;
}

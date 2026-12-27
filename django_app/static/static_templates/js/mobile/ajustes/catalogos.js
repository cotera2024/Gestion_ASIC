    window.sistemaUrls = window.ADMIN_SISTEMA_URLS;

function arrancarAdminSistema() {
  if (!document.getElementById('card-grado')) return;
  console.log("[INIT] Sistema ASIC Móvil - Gestión de Estructura Inicializada.");

  function openModal(el) {
    if (!el) return;
    if (window.jQuery && typeof window.jQuery(el).modal === 'function') {
      window.jQuery(el).modal('show');
    } else if (typeof bootstrap !== 'undefined' && bootstrap.Modal) {
      new bootstrap.Modal(el).show();
    } else {
      el.classList.add('show');
      el.style.display = 'block';
    }
  }

  function closeModal(el) {
    if (!el) return;
    if (window.jQuery && typeof window.jQuery(el).modal === 'function') {
      window.jQuery(el).modal('hide');
    } else {
      el.classList.remove('show');
      el.style.display = 'none';
    }
  }

  const params = new URLSearchParams(window.location.search);
  if (params.get('accion') === 'editar') {
    const modelo = params.get('modelo');
    const el = document.getElementById(`card-${modelo}`);
    if (el) {

      const tabLink = document.getElementById(`tab-${modelo}s`) || document.getElementById(`tab-${modelo}`);
      if (tabLink && window.jQuery) {
        window.jQuery(tabLink).tab('show');
      }
      setTimeout(() => {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        el.style.transform = "scale(1.02)";
        el.classList.add('border-primary');
        setTimeout(() => {
          el.style.transform = "scale(1)";
          el.classList.remove('border-primary');
        }, 1000);
      }, 300);
    }
  }

  const cargoSelect = document.getElementById('cargo-grado-select');
  const cargoChips = document.getElementById('cargo-selected-grados');
  const cargoAddBtn = document.getElementById('cargo-add-grado-btn');
  const modalGradoPicker = document.getElementById('modalGradoPicker');
  const gradePickerList = document.getElementById('grade-picker-list');
  const gradeSearchInput = document.getElementById('grade-picker-search');

  const renderCargoChips = () => {
    if (!cargoSelect || !cargoChips) return;
    cargoChips.querySelectorAll('.chip-grado').forEach(c => c.remove());
    const selectedOptions = Array.from(cargoSelect.options).filter(o => o.selected);
    const placeholder = cargoChips.querySelector('.placeholder-text');

    if (selectedOptions.length === 0) {
      if (placeholder) placeholder.style.display = 'block';
    } else {
      if (placeholder) placeholder.style.display = 'none';
      selectedOptions.forEach(opt => {
        const chip = document.createElement('span');
        chip.className = 'chip-grado badge badge-primary py-2 px-3 mr-1 mb-2 d-inline-flex align-items-center shadow-xs';
        chip.dataset.id = opt.value;
        const labelSpan = document.createElement('span');
        labelSpan.textContent = opt.text;
        const removeIcon = document.createElement('i');
        removeIcon.className = 'fas fa-times-circle ml-2 cursor-pointer btn-remove-chip';
        removeIcon.style.cursor = 'pointer';
        removeIcon.style.fontSize = '0.95rem';
        removeIcon.addEventListener('click', (e) => {
          e.stopPropagation();
          opt.selected = false;
          renderCargoChips();
          syncModalGradosState();
        });
        chip.appendChild(labelSpan);
        chip.appendChild(removeIcon);
        cargoChips.appendChild(chip);
      });
    }
  };

  const syncModalGradosState = () => {
    if (!cargoSelect || !gradePickerList) return;
    const selectedIds = new Set(Array.from(cargoSelect.options).filter(o => o.selected).map(o => o.value));

    gradePickerList.querySelectorAll('.picker-item').forEach(btn => {
      const id = btn.dataset.id;
      const isSelected = selectedIds.has(id);
      const icon = btn.querySelector('.check-icon');

      if (isSelected) {
        btn.classList.add('list-group-item-primary', 'active-picker-item');
        if (icon) icon.className = 'fas fa-check-circle text-primary check-icon fa-lg';
      } else {
        btn.classList.remove('list-group-item-primary', 'active-picker-item');
        if (icon) icon.className = 'far fa-circle text-muted check-icon fa-lg';
      }
    });
  };

  if (cargoAddBtn && modalGradoPicker) {
    cargoAddBtn.addEventListener('click', (e) => {
      e.preventDefault();
      syncModalGradosState();
      openModal(modalGradoPicker);
    });
  }

  gradePickerList?.querySelectorAll('.picker-item').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      const id = btn.dataset.id;
      const name = btn.dataset.label || btn.querySelector('.item-text')?.textContent.trim() || btn.textContent.trim();
      let opt = Array.from(cargoSelect.options).find(o => o.value === String(id));
      if (opt) {
        opt.selected = !opt.selected;
      } else {
        opt = new Option(name, id, true, true);
        cargoSelect.appendChild(opt);
      }
      renderCargoChips();
      syncModalGradosState();
    });
  });

  gradeSearchInput?.addEventListener('input', (e) => {
    const term = e.target.value.toLowerCase().trim();
    gradePickerList?.querySelectorAll('.picker-item').forEach(btn => {
      const text = (btn.dataset.label || btn.textContent).toLowerCase();
      btn.style.display = text.includes(term) ? '' : 'none';
    });
  });

  renderCargoChips();
  syncModalGradosState();

  const funcionModal = document.getElementById('funcion-picker-modal');
  const funcionSelect = document.getElementById('funcion-cargo-select');
  const funcionChips = document.getElementById('funcion-selected-cargos');
  const funcionCargos = document.getElementById('funcion-picker-cargos');
  const funcionAddBtn = document.getElementById('funcion-add-cargo-btn');

  const renderFuncionChips = () => {
    if (!funcionSelect || !funcionChips) return;
    funcionChips.querySelectorAll('.chip-cargo').forEach(c => c.remove());
    const selectedOptions = Array.from(funcionSelect.options).filter(o => o.selected);
    const placeholder = funcionChips.querySelector('.placeholder-text');

    if (selectedOptions.length === 0) {
      if (placeholder) placeholder.style.display = 'block';
    } else {
      if (placeholder) placeholder.style.display = 'none';
      selectedOptions.forEach(opt => {
        const chip = document.createElement('span');
        chip.className = 'chip-cargo badge badge-success py-2 px-3 mr-1 mb-2 d-inline-flex align-items-center shadow-xs';
        chip.dataset.id = opt.value;
        const labelSpan = document.createElement('span');
        labelSpan.textContent = opt.text;
        const removeIcon = document.createElement('i');
        removeIcon.className = 'fas fa-times-circle ml-2 cursor-pointer btn-remove-chip';
        removeIcon.style.cursor = 'pointer';
        removeIcon.style.fontSize = '0.95rem';
        removeIcon.addEventListener('click', (e) => {
          e.stopPropagation();
          opt.selected = false;
          renderFuncionChips();
          syncModalFuncionCargos();
        });
        chip.appendChild(labelSpan);
        chip.appendChild(removeIcon);
        funcionChips.appendChild(chip);
      });
    }
  };

  const syncModalFuncionCargos = () => {
    if (!funcionSelect || !funcionCargos) return;
    const selectedIds = new Set(Array.from(funcionSelect.options).filter(o => o.selected).map(o => o.value));
    funcionCargos.querySelectorAll('.cargo-pick-btn').forEach(btn => {
      const id = btn.dataset.id;
      const isSelected = selectedIds.has(id);
      const icon = btn.querySelector('.check-icon');
      if (isSelected) {
        btn.classList.add('btn-primary', 'text-white');
        btn.classList.remove('btn-light', 'text-dark');
        if (icon) icon.className = 'fas fa-check-circle text-white check-icon ml-2';
      } else {
        btn.classList.remove('btn-primary', 'text-white');
        btn.classList.add('btn-light', 'text-dark');
        if (icon) icon.className = 'far fa-circle text-muted check-icon ml-2';
      }
    });
  };

  if (funcionAddBtn && funcionModal) {
    funcionAddBtn.addEventListener('click', (e) => {
      e.preventDefault();
      openModal(funcionModal);
    });
  }

  document.getElementById('funcion-picker-grades')?.querySelectorAll('.fp-grade').forEach(gradeBtn => {
    gradeBtn.addEventListener('click', (e) => {
      e.preventDefault();
      document.querySelectorAll('#funcion-picker-grades .fp-grade').forEach(b => {
        b.classList.remove('btn-primary', 'text-white');
        b.classList.add('btn-outline-primary');
      });
      gradeBtn.classList.remove('btn-outline-primary');
      gradeBtn.classList.add('btn-primary', 'text-white');

      if (!funcionCargos) return;
      funcionCargos.innerHTML = '<div class="text-center p-4"><div class="spinner-border text-primary spinner-border-sm"></div> <span class="small text-muted ml-2">Cargando cargos...</span></div>';

      const urls = window.ADMIN_SISTEMA_URLS || window.sistemaUrls;
      if (urls && urls.apiCargosPorGrado) {
        fetch(urls.apiCargosPorGrado.replace('0', gradeBtn.dataset.id))
          .then(r => r.json())
          .then(data => {
            funcionCargos.innerHTML = '';
            if (!data.length) {
              funcionCargos.innerHTML = '<p class="text-muted small text-center my-4">Este grado no tiene cargos registrados.</p>';
              return;
            }
            data.forEach(c => {
              const btn = document.createElement('button');
              btn.type = 'button';
              btn.className = 'cargo-pick-btn btn btn-light btn-block text-left d-flex justify-content-between align-items-center py-2 px-3 mb-2 border rounded-lg shadow-xs';
              btn.dataset.id = String(c.id);
              btn.dataset.nombre = c.nombre;
              const nombreSpan = document.createElement('span');
              nombreSpan.className = 'font-weight-bold';
              nombreSpan.textContent = c.nombre;
              const iconEl = document.createElement('i');
              iconEl.className = 'far fa-circle text-muted check-icon ml-2';
              btn.appendChild(nombreSpan);
              btn.appendChild(iconEl);

              btn.addEventListener('click', () => {
                let opt = Array.from(funcionSelect.options).find(o => o.value === String(c.id));
                if (opt) {
                  opt.selected = !opt.selected;
                } else {
                  opt = new Option(c.nombre, String(c.id), true, true);
                  funcionSelect.appendChild(opt);
                }
                renderFuncionChips();
                syncModalFuncionCargos();
              });

              funcionCargos.appendChild(btn);
            });
            syncModalFuncionCargos();
          })
          .catch(() => {
            funcionCargos.innerHTML = '<p class="text-danger small text-center my-4">Error al cargar cargos.</p>';
          });
      }
    });
  });

  renderFuncionChips();

  const cargoForm = document.getElementById('cargo-form');
  if (cargoForm) {
    cargoForm.addEventListener('submit', function(e) {
      const selectedGrados = cargoSelect ? Array.from(cargoSelect.options).filter(o => o.selected) : [];
      if (selectedGrados.length === 0) {
        e.preventDefault();
        alert("Debe asociar el cargo a al menos un grado de instrucción.");
        if (cargoChips) {
          cargoChips.classList.add('border', 'border-danger');
          setTimeout(() => cargoChips.classList.remove('border', 'border-danger'), 2500);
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
          funcionChips.classList.add('border', 'border-danger');
          setTimeout(() => funcionChips.classList.remove('border', 'border-danger'), 2500);
        }
        if (funcionAddBtn) funcionAddBtn.click();
        return false;
      }
    });
  }

  const filterCargosSelect = document.getElementById('filter-cargos-grado-select');
  filterCargosSelect?.addEventListener('change', (e) => {
    const val = e.target.value;
    document.querySelectorAll('#cargo-list-group .cargo-item').forEach(item => {
      const ids = (item.dataset.gradoIds || item.dataset.gradoId || '').split(',').filter(Boolean);
      item.style.display = (val === 'all' || ids.includes(val)) ? '' : 'none';
    });
  });

  const filterFuncionesSelect = document.getElementById('filter-funciones-cargo-select');
  filterFuncionesSelect?.addEventListener('change', (e) => {
    const val = e.target.value;
    document.querySelectorAll('#funcion-list-group .funcion-item').forEach(item => {
      const ids = (item.dataset.cargoIds || item.dataset.cargoId || '').split(',').filter(Boolean);
      item.style.display = (val === 'all' || ids.includes(val)) ? '' : 'none';
    });
  });
}

if (!window.adminSistemaEscuchando) {
  document.addEventListener('DOMContentLoaded', arrancarAdminSistema);
  document.addEventListener('ajaxContentLoaded', arrancarAdminSistema);
  window.adminSistemaEscuchando = true;
};

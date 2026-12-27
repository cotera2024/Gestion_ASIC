document.addEventListener("DOMContentLoaded", function() {

  try {
    if (typeof bootstrap !== 'undefined' && bootstrap.Toast) {
      document.querySelectorAll('.toast').forEach(t => new bootstrap.Toast(t, { delay: 4000 }).show());
    } else if (typeof $ !== 'undefined' && typeof $.fn.toast === 'function') {
      $('.toast').toast({ delay: 4000 }).toast('show');
    }
  } catch (err) {
    console.warn("Toast initialization skipped:", err);
  }

  const toggleBtns = document.querySelectorAll('.toggle-password');
  toggleBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const input = btn.parentElement.querySelector('input');
      const icon = btn.querySelector('i');
      if (input.type === 'password') {
        input.type = 'text';
        icon.classList.replace('fa-eye', 'fa-eye-slash');
      } else {
        input.type = 'password';
        icon.classList.replace('fa-eye-slash', 'fa-eye');
      }
    });
  });

  const step0 = document.getElementById('step-0-cover');
  const step1 = document.getElementById('step-1-personal');
  const step2 = document.getElementById('step-2-security');
  const wizardBadge = document.getElementById('wizard-badge');

  const btnIniciar = document.getElementById('btn-iniciar-wizard');
  const btnCancelar = document.getElementById('btn-cancelar-wizard');
  const btnToStep2 = document.getElementById('btn-to-step2');
  const btnBackToStep1 = document.getElementById('btn-back-to-step1');
  const btnSubmit = document.getElementById('btn-submit-supervisor');
  const btnGenPass = document.getElementById('btn-gen-pass');

  const inpFirstName = document.getElementById('id_first_name');
  const inpLastName = document.getElementById('id_last_name');
  const inpUsername = document.getElementById('id_username');
  const inpPassword = document.getElementById('id_password');
  const inpConfirm = document.getElementById('id_confirm_password');

  const errFirstName = document.getElementById('err-first-name');
  const errLastName = document.getElementById('err-last-name');
  const errUsername = document.getElementById('err-username');

  function bloquearNoLetras(e) {

    if (e.ctrlKey || e.altKey || e.metaKey || e.key.length > 1) return;
    const regexLetras = /^[A-Za-zÁÉÍÓÚáéíóúÑñÜü ]$/;
    if (!regexLetras.test(e.key)) {
      e.preventDefault();
    }
  }

  function sanitizarLetras(input) {
    input.value = input.value.replace(/[^A-Za-zÁÉÍÓÚáéíóúÑñÜü ]/g, '').substring(0, 50);
  }

  if (inpFirstName) {
    inpFirstName.addEventListener('keypress', bloquearNoLetras);
    inpFirstName.addEventListener('input', function() {
      sanitizarLetras(this);
      if (errFirstName) errFirstName.style.display = 'none';
      this.classList.remove('is-invalid');
    });
  }

  if (inpLastName) {
    inpLastName.addEventListener('keypress', bloquearNoLetras);
    inpLastName.addEventListener('input', function() {
      sanitizarLetras(this);
      if (errLastName) errLastName.style.display = 'none';
      this.classList.remove('is-invalid');
    });
  }

  if (inpUsername) {
    inpUsername.addEventListener('input', function() {
      this.value = this.value.replace(/[^a-zA-Z0-9_.-]/g, '').substring(0, 30);
      if (errUsername) errUsername.style.display = 'none';
      this.classList.remove('is-invalid');
      validarCredenciales();
    });
  }

  function mostrarPaso(paso) {
    if (!step0 || !step1 || !step2) return;
    step0.style.display = 'none';
    step1.style.display = 'none';
    step2.style.display = 'none';

    if (paso === 0) {
      step0.style.display = 'block';
      if (wizardBadge) wizardBadge.style.display = 'none';
    } else if (paso === 1) {
      step1.style.display = 'block';
      if (wizardBadge) {
        wizardBadge.innerText = 'Paso 1 de 2';
        wizardBadge.style.display = 'inline-block';
      }
      if (inpFirstName) inpFirstName.focus();
    } else if (paso === 2) {
      step2.style.display = 'block';
      if (wizardBadge) {
        wizardBadge.innerText = 'Paso 2 de 2';
        wizardBadge.style.display = 'inline-block';
      }
      if (inpUsername) inpUsername.focus();
      validarCredenciales();
    }
  }

  if (btnIniciar) {
    btnIniciar.addEventListener('click', () => mostrarPaso(1));
  }

  const coverIcon = document.querySelector('.wizard-cover-icon');
  if (coverIcon) {
    coverIcon.style.cursor = 'pointer';
    coverIcon.addEventListener('click', () => mostrarPaso(1));
  }

  const coverTitle = document.querySelector('#step-0-cover h5');
  if (coverTitle) {
    coverTitle.style.cursor = 'pointer';
    coverTitle.addEventListener('click', () => mostrarPaso(1));
  }

  if (btnCancelar) {
    btnCancelar.addEventListener('click', () => mostrarPaso(0));
  }

  if (btnBackToStep1) {
    btnBackToStep1.addEventListener('click', () => mostrarPaso(1));
  }

  if (btnToStep2) {
    btnToStep2.addEventListener('click', () => {
      let valido = true;
      const fnVal = inpFirstName ? inpFirstName.value.trim() : '';
      const lnVal = inpLastName ? inpLastName.value.trim() : '';

      if (!fnVal || fnVal.length < 2) {
        valido = false;
        if (errFirstName) {
          errFirstName.innerText = 'Ingrese un nombre válido (mínimo 2 letras).';
          errFirstName.style.display = 'block';
        }
        if (inpFirstName) inpFirstName.classList.add('is-invalid');
      }

      if (!lnVal || lnVal.length < 2) {
        valido = false;
        if (errLastName) {
          errLastName.innerText = 'Ingrese un apellido válido (mínimo 2 letras).';
          errLastName.style.display = 'block';
        }
        if (inpLastName) inpLastName.classList.add('is-invalid');
      }

      if (valido) {
        mostrarPaso(2);
      }
    });
  }

  function updateCheck(elemId, isValid) {
    const el = document.getElementById(elemId);
    if (!el) return;
    const icon = el.querySelector('i');
    if (isValid) {
      el.classList.add('req-valid');
      if (icon) {
        icon.className = 'fas fa-check-circle text-success';
      }
    } else {
      el.classList.remove('req-valid');
      if (icon) {
        icon.className = 'far fa-circle text-muted';
      }
    }
  }

  function validarCredenciales() {
    const uVal = inpUsername ? inpUsername.value.trim() : '';
    const pVal = inpPassword ? inpPassword.value : '';
    const cVal = inpConfirm ? inpConfirm.value : '';

    const isLength = pVal.length >= 9 && pVal.length <= 64;
    const isUpper = /[A-Z]/.test(pVal);
    const isSymbol = /[#@%&]/.test(pVal);
    const isMatch = pVal.length > 0 && pVal === cVal;
    const isUsername = uVal.length >= 4;

    updateCheck('req-length', isLength);
    updateCheck('req-upper', isUpper);
    updateCheck('req-symbol', isSymbol);
    updateCheck('req-match', isMatch);

    if (btnSubmit) {
      btnSubmit.disabled = !(isLength && isUpper && isSymbol && isMatch && isUsername);
    }
  }

  if (inpPassword) {
    inpPassword.addEventListener('input', function() {
      if (this.value.length > 64) this.value = this.value.substring(0, 64);
      validarCredenciales();
    });
  }
  if (inpConfirm) {
    inpConfirm.addEventListener('input', function() {
      if (this.value.length > 64) this.value = this.value.substring(0, 64);
      validarCredenciales();
    });
  }

  function generarClaveCriptografica(longitud = 12) {
    const lower = "abcdefghijkmnopqrstuvwxyz";
    const upper = "ABCDEFGHJKLMNPQRSTUVWXYZ";
    const nums = "23456789";
    const syms = "#@%&";
    const all = lower + upper + nums + syms;

    function randomIndex(max) {
      if (window.crypto && window.crypto.getRandomValues) {
        const arr = new Uint32Array(1);
        const limit = Math.floor(0x100000000 / max) * max;
        let val = 0;
        do {
          window.crypto.getRandomValues(arr);
          val = arr[0];
        } while (val >= limit);
        return val % max;
      }
      return Math.floor(Math.random() * max);
    }

    const chars = [
      upper[randomIndex(upper.length)],
      lower[randomIndex(lower.length)],
      nums[randomIndex(nums.length)],
      syms[randomIndex(syms.length)],
    ];
    while (chars.length < longitud) {
      chars.push(all[randomIndex(all.length)]);
    }
    for (let i = chars.length - 1; i > 0; i--) {
      const j = randomIndex(i + 1);
      [chars[i], chars[j]] = [chars[j], chars[i]];
    }
    return chars.join('');
  }

  function copiarTextoSeguro(texto) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(texto).then(() => true).catch(() => false);
    }
    try {
      const ta = document.createElement('textarea');
      ta.value = texto;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand('copy');
      document.body.removeChild(ta);
      return Promise.resolve(ok);
    } catch (_) {
      return Promise.resolve(false);
    }
  }

  function mostrarCampoClave(input) {
    if (!input) return;
    input.type = 'text';
    const icon = input.parentElement?.querySelector('.toggle-password i');
    if (icon) {
      icon.classList.remove('fa-eye');
      icon.classList.add('fa-eye-slash');
    }
  }

  if (btnGenPass) {
    btnGenPass.addEventListener('click', function(e) {
      e.preventDefault();
      const generated = generarClaveCriptografica(12);
      if (inpPassword) {
        inpPassword.value = generated;
        mostrarCampoClave(inpPassword);
      }
      if (inpConfirm) {
        inpConfirm.value = generated;
        mostrarCampoClave(inpConfirm);
      }
      validarCredenciales();

      copiarTextoSeguro(generated).then((copiada) => {
        const hint = document.getElementById('pass-generated-hint');
        if (hint) {
          hint.textContent = copiada
            ? `Clave generada y copiada al portapapeles: ${generated}`
            : `Clave generada (anótela antes de registrar): ${generated}`;
          hint.classList.remove('d-none');
        }
      });

      const oldHtml = btnGenPass.innerHTML;
      btnGenPass.innerHTML = '<i class="fas fa-check text-success me-1"></i> ¡Generada y copiada!';
      setTimeout(() => { btnGenPass.innerHTML = oldHtml; }, 2200);
    });
  }

  const modalResetEl = document.getElementById('modalResetClaveSupervisor');
  const formReset = document.getElementById('formResetClaveSupervisor');
  const resetUserLabel = document.getElementById('reset-sup-username');
  const resetFeedback = document.getElementById('reset-clave-feedback');
  const resetP1 = document.getElementById('reset_new_password1');
  const resetP2 = document.getElementById('reset_new_password2');
  const btnGenReset = document.getElementById('btn-gen-reset-pass');
  const btnGuardarReset = document.getElementById('btn-guardar-reset-clave');

  function validarResetClave() {
    const p1 = resetP1 ? resetP1.value : '';
    const p2 = resetP2 ? resetP2.value : '';
    const okLen = p1.length >= 9 && p1.length <= 64;
    const okUp = /[A-Z]/.test(p1);
    const okSym = /[#@%&]/.test(p1);
    const okMatch = p1.length > 0 && p1 === p2;

    updateCheck('reset-req-length', okLen);
    updateCheck('reset-req-upper', okUp);
    updateCheck('reset-req-symbol', okSym);
    updateCheck('reset-req-match', okMatch);

    if (btnGuardarReset) {
      btnGuardarReset.disabled = !(okLen && okUp && okSym && okMatch);
    }
  }

  function abrirModalReset() {
    if (!modalResetEl) return;
    if (window.jQuery && typeof window.jQuery(modalResetEl).modal === 'function') {
      window.jQuery(modalResetEl).modal('show');
    } else if (typeof bootstrap !== 'undefined' && bootstrap.Modal) {
      bootstrap.Modal.getOrCreateInstance(modalResetEl).show();
    }
  }

  function cerrarModalReset() {
    if (!modalResetEl) return;
    if (window.jQuery && typeof window.jQuery(modalResetEl).modal === 'function') {
      window.jQuery(modalResetEl).modal('hide');
    } else if (typeof bootstrap !== 'undefined' && bootstrap.Modal) {
      bootstrap.Modal.getOrCreateInstance(modalResetEl).hide();
    }
  }

  document.querySelectorAll('.btn-abrir-reset-clave').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (!formReset) return;
      formReset.action = btn.dataset.url || '';
      if (resetUserLabel) resetUserLabel.textContent = '@' + (btn.dataset.username || '');
      if (resetP1) { resetP1.value = ''; resetP1.type = 'password'; }
      if (resetP2) { resetP2.value = ''; resetP2.type = 'password'; }
      if (resetFeedback) {
        resetFeedback.className = 'alert d-none py-2 px-3 small mb-3';
        resetFeedback.textContent = '';
      }
      validarResetClave();
      abrirModalReset();
    });
  });

  if (resetP1) resetP1.addEventListener('input', validarResetClave);
  if (resetP2) resetP2.addEventListener('input', validarResetClave);

  if (btnGenReset) {
    btnGenReset.addEventListener('click', () => {
      const clave = generarClaveCriptografica(12);
      if (resetP1) { resetP1.value = clave; mostrarCampoClave(resetP1); }
      if (resetP2) { resetP2.value = clave; mostrarCampoClave(resetP2); }
      validarResetClave();
      copiarTextoSeguro(clave).then((copiada) => {
        if (resetFeedback) {
          resetFeedback.className = 'alert alert-info py-2 px-3 small mb-3';
          resetFeedback.textContent = copiada
            ? `Nueva clave copiada al portapapeles: ${clave}`
            : `Nueva clave generada (anótela): ${clave}`;
        }
      });
    });
  }

  if (formReset) {
    formReset.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (!formReset.action || !btnGuardarReset) return;
      const textoOriginal = btnGuardarReset.innerHTML;
      btnGuardarReset.disabled = true;
      btnGuardarReset.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span> Guardando...';
      try {
        const resp = await fetch(formReset.action, {
          method: 'POST',
          headers: { 'X-Requested-With': 'XMLHttpRequest' },
          body: new FormData(formReset),
        });
        const data = await resp.json();
        if (data.ok) {
          if (resetFeedback) {
            resetFeedback.className = 'alert alert-success py-2 px-3 small mb-3';
            resetFeedback.textContent = data.mensaje || 'Contraseña restablecida correctamente.';
          }
          setTimeout(() => cerrarModalReset(), 1200);
        } else {
          if (resetFeedback) {
            resetFeedback.className = 'alert alert-danger py-2 px-3 small mb-3';
            resetFeedback.textContent = data.error || 'No se pudo actualizar la contraseña.';
          }
          btnGuardarReset.disabled = false;
        }
      } catch (_) {
        if (resetFeedback) {
          resetFeedback.className = 'alert alert-danger py-2 px-3 small mb-3';
          resetFeedback.textContent = 'Error de conexión. Intente de nuevo.';
        }
        btnGuardarReset.disabled = false;
      } finally {
        btnGuardarReset.innerHTML = textoOriginal;
      }
    });
  }

  const serverErrors = document.getElementById('server-form-errors');
  if (serverErrors) {
    const textErrors = serverErrors.innerText.toLowerCase();
    if (textErrors.includes('usuario') || textErrors.includes('contraseña')) {
      mostrarPaso(2);
    } else {
      mostrarPaso(1);
    }
  }
});

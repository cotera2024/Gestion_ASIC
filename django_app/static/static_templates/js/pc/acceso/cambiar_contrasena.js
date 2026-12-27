let _oldPassInput = null;
let _newPassInput = null;
let _confirmPassInput = null;
let _validarClavePc = null;

document.addEventListener("DOMContentLoaded", function() {
    const inputs = document.querySelectorAll('.django-form-grid input');

    inputs.forEach(input => {
        if (input.name === 'new_password1' || input.name === 'new_password') {
            _newPassInput = input;
            input.placeholder = "Ingrese nueva contraseña...";
        } else if (input.name === 'old_password') {
            _oldPassInput = input;
            input.placeholder = "Contraseña actual...";
        } else if (input.name === 'new_password2' || input.name.includes('confirm')) {
            _confirmPassInput = input;
            input.placeholder = "Confirme nueva contraseña...";
        }

        if (input.type === 'password' && input.parentElement && !input.parentElement.querySelector('.toggle-eye-pc')) {
            const parent = input.parentElement;
            const wrap = document.createElement('div');
            wrap.style.position = 'relative';
            wrap.style.display = 'flex';
            wrap.style.alignItems = 'center';
            parent.insertBefore(wrap, input);
            wrap.appendChild(input);
            input.style.paddingRight = '38px';

            const btnEye = document.createElement('button');
            btnEye.type = 'button';
            btnEye.className = 'toggle-eye-pc';
            btnEye.tabIndex = -1;
            btnEye.title = 'Mostrar u ocultar contraseña';
            btnEye.style.cssText = 'position:absolute;right:10px;background:none;border:none;color:#64748b;cursor:pointer;padding:4px;';
            btnEye.innerHTML = '<i class="fas fa-eye"></i>';
            btnEye.addEventListener('click', () => {
                const icon = btnEye.querySelector('i');
                if (input.type === 'password') {
                    input.type = 'text';
                    if (icon) icon.className = 'fas fa-eye-slash';
                } else {
                    input.type = 'password';
                    if (icon) icon.className = 'fas fa-eye';
                }
            });
            wrap.appendChild(btnEye);
        }
    });

    function updateCheck(elementId, isValid) {
        const el = document.getElementById(elementId);
        if (!el) return;
        const icon = el.querySelector('i');
        if (isValid) {
            el.classList.add('req-valid');
            if (icon) {
                icon.classList.remove('far', 'fa-circle');
                icon.classList.add('fas', 'fa-check-circle');
            }
        } else {
            el.classList.remove('req-valid');
            if (icon) {
                icon.classList.remove('fas', 'fa-check-circle');
                icon.classList.add('far', 'fa-circle');
            }
        }
    }

    function validateRealTime() {
        const val = _newPassInput ? _newPassInput.value : '';
        const confVal = _confirmPassInput ? _confirmPassInput.value : '';
        const oldOk = _oldPassInput ? _oldPassInput.value.trim().length > 0 : true;

        const isLength = val.length >= 9 && val.length <= 64;
        const isUpper = /[A-Z]/.test(val);
        const isSymbol = /[#@%&]/.test(val);
        const isMatch = val.length > 0 && val === confVal;

        updateCheck('req-length', isLength);
        updateCheck('req-upper', isUpper);
        updateCheck('req-symbol', isSymbol);
        updateCheck('req-match', isMatch);

        const btn = document.getElementById('btnSubmit');
        const shield = document.getElementById('mainShield');
        const todoValido = isLength && isUpper && isSymbol && isMatch && oldOk;

        if (btn) btn.disabled = !todoValido;
        if (shield) shield.classList.toggle('shield-valid', todoValido);
    }

    _validarClavePc = validateRealTime;
    if (_oldPassInput) _oldPassInput.addEventListener('input', validateRealTime);
    if (_newPassInput) _newPassInput.addEventListener('input', validateRealTime);
    if (_confirmPassInput) _confirmPassInput.addEventListener('input', validateRealTime);

    validateRealTime();
    generatePassword();
});

function updateLen(val) {
    const el = document.getElementById('char-count');
    if (el) el.innerText = val;
}

function _randomIdxSeguro(max) {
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

function generatePassword() {

    if (!document.getElementById('pass-length')) return;
    const length = parseInt(document.getElementById('pass-length').value, 10) || 12;
    const useUpper = document.getElementById('inc-upper').checked;
    const useSym = document.getElementById('inc-sym').checked;

    const lower = "abcdefghijkmnopqrstuvwxyz";
    const upper = "ABCDEFGHJKLMNPQRSTUVWXYZ";
    const nums = "23456789";
    const syms = "#@%&";

    let chars = lower + nums;
    const password = [];

    if (useUpper) {
        chars += upper;
        password.push(upper[_randomIdxSeguro(upper.length)]);
    }
    if (useSym) {
        chars += syms;
        password.push(syms[_randomIdxSeguro(syms.length)]);
    }
    password.push(lower[_randomIdxSeguro(lower.length)]);
    password.push(nums[_randomIdxSeguro(nums.length)]);

    while (password.length < length) {
        password.push(chars[_randomIdxSeguro(chars.length)]);
    }

    for (let i = password.length - 1; i > 0; i--) {
        const j = _randomIdxSeguro(i + 1);
        [password[i], password[j]] = [password[j], password[i]];
    }

    document.getElementById('pass-output').innerText = password.join('');

    const btn = document.getElementById('btn-copy');
    if (btn) {
        btn.innerText = "Copiar";
        btn.style.color = "white";
    }
}

function copyPassword() {
    const out = document.getElementById('pass-output');
    if (!out) return;
    const txt = out.innerText;
    const marcarCopiado = () => {
        const btn = document.getElementById('btn-copy');
        if (btn) {
            btn.innerText = "¡Copiado!";
            btn.style.color = "#0aff60";
        }
    };
    if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(txt).then(marcarCopiado).catch(() => {});
        return;
    }
    try {
        const ta = document.createElement('textarea');
        ta.value = txt;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
        marcarCopiado();
    } catch (_) {}
}

function applyGeneratedPassword() {
    const out = document.getElementById('pass-output');
    if (!out) return;
    const txt = out.innerText;
    if (_newPassInput) _newPassInput.value = txt;
    if (_confirmPassInput) _confirmPassInput.value = txt;
    if (typeof _validarClavePc === 'function') _validarClavePc();
    copyPassword();
    toggleGenerator();
}

function toggleGenerator() {
    const el = document.getElementById('draggable-gen');
    if (!el) return;
    el.style.display = (el.style.display === 'none' || el.style.display === '') ? 'block' : 'none';
}

const dragEl = document.getElementById("draggable-gen");
const dragHead = document.getElementById("drag-header");
let pos1 = 0, pos2 = 0, pos3 = 0, pos4 = 0;

if (dragHead) {
    dragHead.onmousedown = function(e) {
        e.preventDefault();
        pos3 = e.clientX; pos4 = e.clientY;
        document.onmouseup = function() { document.onmouseup = null; document.onmousemove = null; };
        document.onmousemove = function(e) {
            e.preventDefault();
            pos1 = pos3 - e.clientX; pos2 = pos4 - e.clientY;
            pos3 = e.clientX; pos4 = e.clientY;
            dragEl.style.top = (dragEl.offsetTop - pos2) + "px";
            dragEl.style.left = (dragEl.offsetLeft - pos1) + "px";
            dragEl.style.transform = "none";
        };
    };
}

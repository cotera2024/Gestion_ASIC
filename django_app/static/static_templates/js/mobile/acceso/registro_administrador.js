document.addEventListener('DOMContentLoaded', function () {
    const p1 = document.getElementById('mob_password');
    const p2 = document.getElementById('mob_confirm_password');
    const btn = document.getElementById('mobBtnSubmit');

    function checkMobilePass() {
        const v1 = p1 ? p1.value : '';
        const v2 = p2 ? p2.value : '';

        const isLen = v1.length >= 9 && v1.length <= 64;
        const isUp = /[A-Z]/.test(v1);
        const isSym = /[#@%&]/.test(v1);
        const isMatch = v1.length > 0 && v2.length > 0 && v1 === v2;

        setReq('m-req-len', isLen);
        setReq('m-req-upper', isUp);
        setReq('m-req-sym', isSym);
        setReq('m-req-match', isMatch);

        const ok = isLen && isUp && isSym && isMatch;
        if (btn) btn.disabled = !ok;
        return ok;
    }

    function setReq(id, valid) {
        const el = document.getElementById(id);
        if (!el) return;
        const icon = el.querySelector('i');
        if (valid) {
            el.classList.add('mobile-req-valid');
            if (icon) icon.className = 'fas fa-check-circle';
        } else {
            el.classList.remove('mobile-req-valid');
            if (icon) icon.className = 'far fa-circle';
        }
    }

    if (p1) p1.addEventListener('input', checkMobilePass);
    if (p2) p2.addEventListener('input', checkMobilePass);

    window.toggleMobilePass = function(id, btnEl) {
        const input = document.getElementById(id);
        if (!input) return;
        const icon = btnEl.querySelector('i');
        if (input.type === 'password') {
            input.type = 'text';
            if (icon) icon.className = 'fas fa-eye-slash';
        } else {
            input.type = 'password';
            if (icon) icon.className = 'fas fa-eye';
        }
    };

    window.generateMobilePassword = function() {
        const lower = "abcdefghjkmnpqrstuvwxyz";
        const upper = "ABCDEFGHJKMNPQRSTUVWXYZ";
        const nums = "23456789";
        const syms = "#@%&";

        let pwd = "";
        pwd += upper[Math.floor(Math.random() * upper.length)];
        pwd += upper[Math.floor(Math.random() * upper.length)];
        pwd += syms[Math.floor(Math.random() * syms.length)];
        pwd += syms[Math.floor(Math.random() * syms.length)];
        pwd += nums[Math.floor(Math.random() * nums.length)];
        pwd += lower[Math.floor(Math.random() * lower.length)];

        const all = lower + upper + nums + syms;
        while (pwd.length < 14) {
            pwd += all[Math.floor(Math.random() * all.length)];
        }
        pwd = pwd.split('').sort(() => 0.5 - Math.random()).join('');

        if (p1) p1.value = pwd;
        if (p2) p2.value = pwd;

        checkMobilePass();

        if (navigator.clipboard) {
            navigator.clipboard.writeText(pwd).catch(() => {});
        }
    };

    const mFirst = document.getElementById('mob_first_name');
    const mLast = document.getElementById('mob_last_name');

    function cleanMobileName() {
        const orig = this.value;
        const cleaned = orig.replace(/[^A-Za-zÁÉÍÓÚáéíóúÑñÜü\s]/g, '').substring(0, 50);
        if (orig !== cleaned) {
            this.value = cleaned;
        }
    }

    if (mFirst) {
        mFirst.addEventListener('input', cleanMobileName);
        mFirst.addEventListener('paste', function() { setTimeout(() => cleanMobileName.call(mFirst), 10); });
    }
    if (mLast) {
        mLast.addEventListener('input', cleanMobileName);
        mLast.addEventListener('paste', function() { setTimeout(() => cleanMobileName.call(mLast), 10); });
    }

    function marcarError(campo, mensaje) {
        let aviso = campo.parentElement.parentElement.querySelector('.js-error-campo');
        campo.style.borderColor = mensaje ? '#f87171' : '';
        if (!mensaje) {
            if (aviso) aviso.remove();
            return;
        }
        if (!aviso) {
            aviso = document.createElement('small');
            aviso.className = 'js-error-campo d-block mt-1';
            aviso.style.color = '#fca5a5';
            campo.parentElement.parentElement.appendChild(aviso);
        }
        aviso.textContent = mensaje;
    }

    [[mFirst, 'El nombre debe tener al menos 2 caracteres.'], [mLast, 'El apellido debe tener al menos 2 caracteres.']].forEach(function (par) {
        if (!par[0]) return;
        par[0].addEventListener('blur', function () {
            const largo = this.value.trim().length;
            marcarError(this, largo > 0 && largo < 2 ? par[1] : '');
        });
    });

    function limitar(id, patron, maximo) {
        const campo = document.getElementById(id);
        if (!campo) return;
        campo.addEventListener('input', function () {
            let valor = patron ? this.value.replace(patron, '') : this.value;
            valor = valor.substring(0, maximo);
            if (valor !== this.value) this.value = valor;
        });
    }
    limitar('mob_username', /[^a-zA-Z0-9_.-]/g, 30);
    limitar('mob_email', null, 100);
    limitar('mob_respuesta_1', null, 100);
    limitar('mob_respuesta_2', null, 100);
    limitar('mob_password', null, 64);
    limitar('mob_confirm_password', null, 64);

    const mForm = document.getElementById('mobileSignupForm');
    if (mForm) {
        mForm.addEventListener('submit', function(e) {
            const pattern = /^[A-Za-zÁÉÍÓÚáéíóúÑñÜü\s]{2,}$/;
            let err = false;
            if (mFirst && !pattern.test(mFirst.value.trim())) {
                err = true;
                marcarError(mFirst, mFirst.value.trim() ? 'Solo letras y espacios, sin números ni caracteres raros.' : 'El nombre es obligatorio.');
            }
            if (mLast && !pattern.test(mLast.value.trim())) {
                err = true;
                marcarError(mLast, mLast.value.trim() ? 'Solo letras y espacios, sin números ni caracteres raros.' : 'El apellido es obligatorio.');
            }
            if (!checkMobilePass()) {
                err = true;
            }
            if (err) {
                e.preventDefault();
            }
        });
    }

    checkMobilePass();
});

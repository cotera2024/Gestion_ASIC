    document.addEventListener('DOMContentLoaded', function() {
        const pass1 = document.getElementById('pass1');
        const pass2 = document.getElementById('pass2');
        const btn = document.getElementById('btn-submit');

        const reqLength = document.getElementById('req-length');
        const reqUpper = document.getElementById('req-upper');
        const reqSpecial = document.getElementById('req-special');
        const reqMatch = document.getElementById('req-match');

        function validatePassword() {
            const val = pass1.value;

            const isLongEnough = val.length > 8;
            updateStatus(reqLength, isLongEnough);

            const hasUpper = /[A-Z]/.test(val);
            updateStatus(reqUpper, hasUpper);

            const hasSpecial = /[#@%&]/.test(val);
            updateStatus(reqSpecial, hasSpecial);

            const passwordsMatch = val.length > 0 && pass2.value.length > 0 && val === pass2.value;
            updateStatus(reqMatch, passwordsMatch);

            if (isLongEnough && hasUpper && hasSpecial && passwordsMatch) {
                btn.disabled = false;
            } else {
                btn.disabled = true;
            }
        }

        function updateStatus(element, isMet) {
            if (!element) return;
            const icon = element.querySelector('i');
            if (isMet) {
                element.classList.add('req-met');
                if (icon) icon.classList.replace('fa-circle-notch', 'fa-check-circle');
            } else {
                element.classList.remove('req-met');
                if (icon) icon.classList.replace('fa-check-circle', 'fa-circle-notch');
            }
        }

        window.toggleMobileEye = function(fieldId, btnEl) {
            const input = document.getElementById(fieldId);
            if (!input) return;
            const icon = btnEl.querySelector('i');
            if (input.type === 'password') {
                input.type = 'text';
                if (icon) { icon.classList.remove('fa-eye'); icon.classList.add('fa-eye-slash'); }
            } else {
                input.type = 'password';
                if (icon) { icon.classList.remove('fa-eye-slash'); icon.classList.add('fa-eye'); }
            }
        };

        pass1.addEventListener('input', validatePassword);
        pass2.addEventListener('input', validatePassword);

        document.getElementById('reset-form').addEventListener('submit', function() {
            btn.innerHTML = 'ACTUALIZANDO... <i class="fas fa-sync fa-spin ml-2"></i>';
            btn.style.opacity = '0.7';
            btn.style.pointerEvents = 'none';
        });
    });

    document.addEventListener('DOMContentLoaded', function() {

        const inputs = document.querySelectorAll('.target-input');
        if(inputs.length < 2) return;

        const pass1 = inputs[0];
        const pass2 = inputs[1];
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

        window.togglePassEye = function(fieldId, btnEl) {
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

        const form = document.getElementById('reset-form');
        if(form) {
            form.addEventListener('submit', function() {
                btn.innerHTML = 'Guardando... <i class="fas fa-sync fa-spin ml-2"></i>';
                btn.style.opacity = '0.7';
                btn.style.pointerEvents = 'none';
            });
        }
    });

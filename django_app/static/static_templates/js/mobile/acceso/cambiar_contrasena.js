document.addEventListener('DOMContentLoaded', function () {
    const passForm = document.getElementById('passForm');
    if (!passForm) return;

    const inputs = passForm.querySelectorAll('input[type="password"], input.form-control-vault');
    const oldPass = inputs[0];
    const newPass = inputs[1];
    const confPass = inputs[2];

    const badgeLen = document.getElementById('badge-len');
    const badgeUpper = document.getElementById('badge-upper');
    const badgeSym = document.getElementById('badge-sym');
    const badgeMatch = document.getElementById('badge-match');
    const submitBtn = document.getElementById('submitBtn');

    const toggleEyes = document.querySelectorAll('.toggle-eye');
    toggleEyes.forEach((eye) => {
        eye.addEventListener('click', function () {
            const input = this.closest('.input-tech-group').querySelector('input');
            if (!input) return;
            if (input.type === 'password') {
                input.type = 'text';
                this.classList.remove('fa-eye');
                this.classList.add('fa-eye-slash');
            } else {
                input.type = 'password';
                this.classList.remove('fa-eye-slash');
                this.classList.add('fa-eye');
            }
        });
    });

    function validateRequirements() {
        const val = newPass ? newPass.value : '';
        const confVal = confPass ? confPass.value : '';

        const hasLen = val.length >= 9 && val.length <= 64;
        const hasUpper = /[A-Z]/.test(val);
        const hasSym = /[#@%&]/.test(val);
        const hasMatch = val.length > 0 && val === confVal;

        updateBadge(badgeLen, hasLen);
        updateBadge(badgeUpper, hasUpper);
        updateBadge(badgeSym, hasSym);
        updateBadge(badgeMatch, hasMatch);

        const oldValid = oldPass ? oldPass.value.trim().length > 0 : true;
        if (submitBtn) {
            submitBtn.disabled = !(hasLen && hasUpper && hasSym && hasMatch && oldValid);
        }
    }

    function updateBadge(el, isValid) {
        if (!el) return;
        const icon = el.querySelector('i');
        if (isValid) {
            el.classList.add('req-valid');
            if (icon) {
                icon.className = 'fas fa-check-circle';
            }
        } else {
            el.classList.remove('req-valid');
            if (icon) {
                icon.className = 'far fa-circle';
            }
        }
    }

    if (newPass) newPass.addEventListener('input', validateRequirements);
    if (confPass) confPass.addEventListener('input', validateRequirements);
    if (oldPass) oldPass.addEventListener('input', validateRequirements);

    const btnOpenGen = document.getElementById('btnOpenGen');
    const backdrop = document.getElementById('backdrop');
    const genSheet = document.getElementById('genSheet');
    const genOutput = document.getElementById('genOutput');
    const rangeLen = document.getElementById('rangeLen');
    const lenDisplay = document.getElementById('lenDisplay');
    const btnRegen = document.getElementById('btnRegen');
    const btnApplyGen = document.getElementById('btnApplyGen');

    function randomIdxSeguro(max) {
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

    function generateRandomPassword(length = 12) {
        const lower = "abcdefghijkmnopqrstuvwxyz";
        const upper = "ABCDEFGHJKLMNPQRSTUVWXYZ";
        const nums = "23456789";
        const syms = "#@%&";
        const all = lower + upper + nums + syms;

        let pass = [
            upper[randomIdxSeguro(upper.length)],
            syms[randomIdxSeguro(syms.length)],
            nums[randomIdxSeguro(nums.length)],
            lower[randomIdxSeguro(lower.length)],
        ];

        for (let i = pass.length; i < length; i++) {
            pass.push(all[randomIdxSeguro(all.length)]);
        }

        for (let i = pass.length - 1; i > 0; i--) {
            const j = randomIdxSeguro(i + 1);
            [pass[i], pass[j]] = [pass[j], pass[i]];
        }

        return pass.join('');
    }

    function refreshGen() {
        const len = rangeLen ? parseInt(rangeLen.value, 10) : 12;
        if (lenDisplay) lenDisplay.innerText = len;
        const pass = generateRandomPassword(len);
        if (genOutput) genOutput.innerText = pass;
    }

    function openSheet() {
        refreshGen();
        if (backdrop) backdrop.style.display = 'block';
        if (genSheet) genSheet.classList.add('active');
    }

    function closeSheet() {
        if (backdrop) backdrop.style.display = 'none';
        if (genSheet) genSheet.classList.remove('active');
    }

    if (btnOpenGen) btnOpenGen.addEventListener('click', openSheet);
    if (backdrop) backdrop.addEventListener('click', closeSheet);
    if (rangeLen) rangeLen.addEventListener('input', refreshGen);
    if (btnRegen) btnRegen.addEventListener('click', refreshGen);

    if (btnApplyGen) {
        btnApplyGen.addEventListener('click', function () {
            const generated = genOutput ? genOutput.innerText : '';
            if (newPass) newPass.value = generated;
            if (confPass) confPass.value = generated;
            validateRequirements();
            closeSheet();
        });
    }
});

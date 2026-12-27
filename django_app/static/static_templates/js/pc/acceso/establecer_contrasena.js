document.addEventListener('DOMContentLoaded', function() {
    const p1 = document.getElementById('id_new_password');
    const p2 = document.getElementById('id_confirm_password');

    function checkPass() {
        const v1 = p1 ? p1.value : '';
        const v2 = p2 ? p2.value : '';

        const isLen = v1.length >= 9 && v1.length <= 64;
        const isUp = /[A-Z]/.test(v1);
        const isSym = /[#@%&]/.test(v1);
        const isMatch = v1.length > 0 && v2.length > 0 && v1 === v2;

        setReq('req-len', isLen);
        setReq('req-up', isUp);
        setReq('req-sym', isSym);
        setReq('req-match', isMatch);
    }

    function setReq(id, ok) {
        const el = document.getElementById(id);
        if (!el) return;
        const ic = el.querySelector('i');
        if (ok) {
            el.classList.add('req-valid');
            if (ic) ic.className = 'fas fa-check-circle';
        } else {
            el.classList.remove('req-valid');
            if (ic) ic.className = 'far fa-circle';
        }
    }

    if (p1) p1.addEventListener('input', checkPass);
    if (p2) p2.addEventListener('input', checkPass);
});

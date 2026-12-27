document.addEventListener("DOMContentLoaded", function () {
    const passInput = document.getElementById("id_password");
    const confirmInput = document.getElementById("id_confirm_password");
    const mainShield = document.getElementById("mainShield");
    const btnSubmit = document.getElementById("btnSubmit");

    function validateRealTime() {
        const val = passInput ? passInput.value : "";
        const confirmVal = confirmInput ? confirmInput.value : "";

        const isLength = val.length >= 9 && val.length <= 64;
        const isUpper = /[A-Z]/.test(val);
        const isSymbol = /[#@%&]/.test(val);
        const isMatch = val.length > 0 && confirmVal.length > 0 && val === confirmVal;

        updateCheck("req-length", isLength);
        updateCheck("req-upper", isUpper);
        updateCheck("req-symbol", isSymbol);
        updateCheck("req-match", isMatch);

        const allValid = isLength && isUpper && isSymbol && isMatch;

        if (mainShield) {
            if (allValid) {
                mainShield.classList.add("shield-valid");
            } else {
                mainShield.classList.remove("shield-valid");
            }
        }

        if (btnSubmit) {
            btnSubmit.disabled = !allValid;
        }

        return allValid;
    }

    function updateCheck(elementId, isValid) {
        const el = document.getElementById(elementId);
        if (!el) return;
        const icon = el.querySelector("i");

        if (isValid) {
            el.classList.add("req-valid");
            if (icon) {
                icon.className = "fas fa-check-circle";
            }
        } else {
            el.classList.remove("req-valid");
            if (icon) {
                icon.className = "far fa-circle";
            }
        }
    }

    if (passInput) {
        passInput.addEventListener("input", function() {
            if (this.value.length > 64) this.value = this.value.substring(0, 64);
            validateRealTime();
        });
    }
    if (confirmInput) {
        confirmInput.addEventListener("input", function() {
            if (this.value.length > 64) this.value = this.value.substring(0, 64);
            validateRealTime();
        });
    }

    const firstNameInput = document.getElementById("id_first_name");
    const lastNameInput = document.getElementById("id_last_name");

    function blockNonLetters(e) {
        if (e.ctrlKey || e.altKey || e.metaKey || e.key.length > 1) return;
        if (!/^[A-Za-zÁÉÍÓÚáéíóúÑñÜü\s]$/.test(e.key)) {
            e.preventDefault();
        }
    }

    function sanitizeNameInput() {
        const original = this.value;

        let cleaned = original.replace(/[^A-Za-zÁÉÍÓÚáéíóúÑñÜü\s]/g, "");
        if (cleaned.length > 50) cleaned = cleaned.substring(0, 50);
        if (original !== cleaned) {
            this.value = cleaned;
        }
        if (this.value.trim().length >= 2) {
            clearFieldError(this);
        }
    }

    function highlightFieldError(input, msg) {
        input.classList.add("is-invalid");
        input.style.borderColor = "#ef4444";
        const parent = input.closest(".form-field-group");
        if (parent) {
            let errEl = parent.querySelector(".error-feedback.js-custom-err");
            if (!errEl) {
                errEl = document.createElement("div");
                errEl.className = "error-feedback js-custom-err";
                parent.appendChild(errEl);
            }
            errEl.innerHTML = `<i class="fas fa-times-circle"></i> ${msg}`;
            errEl.style.display = "flex";
        }
    }

    function clearFieldError(input) {
        input.classList.remove("is-invalid");
        input.style.borderColor = "";
        const parent = input.closest(".form-field-group");
        if (parent) {
            const errEl = parent.querySelector(".error-feedback.js-custom-err");
            if (errEl) errEl.remove();
        }
    }

    if (firstNameInput) {
        firstNameInput.addEventListener("keypress", blockNonLetters);
        firstNameInput.addEventListener("input", sanitizeNameInput);
        firstNameInput.addEventListener("paste", function () {
            setTimeout(() => sanitizeNameInput.call(firstNameInput), 10);
        });
        firstNameInput.addEventListener("blur", function () {
            const val = this.value.trim();
            if (val.length > 0 && val.length < 2) {
                highlightFieldError(this, "El nombre debe tener al menos 2 caracteres.");
            }
        });
    }

    if (lastNameInput) {
        lastNameInput.addEventListener("keypress", blockNonLetters);
        lastNameInput.addEventListener("input", sanitizeNameInput);
        lastNameInput.addEventListener("paste", function () {
            setTimeout(() => sanitizeNameInput.call(lastNameInput), 10);
        });
        lastNameInput.addEventListener("blur", function () {
            const val = this.value.trim();
            if (val.length > 0 && val.length < 2) {
                highlightFieldError(this, "El apellido debe tener al menos 2 caracteres.");
            }
        });
    }

    const usernameInput = document.getElementById("id_username");
    if (usernameInput) {
        usernameInput.addEventListener("input", function() {
            this.value = this.value.replace(/[^a-zA-Z0-9_.-]/g, '').substring(0, 30);
        });
    }
    const emailInput = document.getElementById("id_email");
    if (emailInput) {
        emailInput.addEventListener("input", function() {
            if (this.value.length > 100) this.value = this.value.substring(0, 100);
        });
    }
    const resp1 = document.getElementById("id_respuesta_1");
    if (resp1) {
        resp1.addEventListener("input", function() {
            if (this.value.length > 100) this.value = this.value.substring(0, 100);
        });
    }
    const resp2 = document.getElementById("id_respuesta_2");
    if (resp2) {
        resp2.addEventListener("input", function() {
            if (this.value.length > 100) this.value = this.value.substring(0, 100);
        });
    }

    const signupForm = document.getElementById("adminSignupForm");
    if (signupForm) {
        signupForm.addEventListener("submit", function (e) {
            let hasError = false;
            const namePattern = /^[A-Za-zÁÉÍÓÚáéíóúÑñÜü\s]{2,}$/;

            if (firstNameInput) {
                const fVal = firstNameInput.value.trim();
                if (!fVal) {
                    hasError = true;
                    highlightFieldError(firstNameInput, "El nombre es obligatorio.");
                } else if (!namePattern.test(fVal)) {
                    hasError = true;
                    highlightFieldError(firstNameInput, "Solo letras y espacios, sin números ni caracteres raros.");
                } else {
                    clearFieldError(firstNameInput);
                }
            }

            if (lastNameInput) {
                const lVal = lastNameInput.value.trim();
                if (!lVal) {
                    hasError = true;
                    highlightFieldError(lastNameInput, "El apellido es obligatorio.");
                } else if (!namePattern.test(lVal)) {
                    hasError = true;
                    highlightFieldError(lastNameInput, "Solo letras y espacios, sin números ni caracteres raros.");
                } else {
                    clearFieldError(lastNameInput);
                }
            }

            if (!validateRealTime()) {
                hasError = true;
            }

            if (hasError) {
                e.preventDefault();
                e.stopPropagation();
            }
        });
    }

    window.togglePassVisibility = function (fieldId, btnEl) {
        const input = document.getElementById(fieldId);
        if (!input) return;
        const icon = btnEl.querySelector("i");
        if (input.type === "password") {
            input.type = "text";
            if (icon) {
                icon.classList.remove("fa-eye");
                icon.classList.add("fa-eye-slash");
            }
        } else {
            input.type = "password";
            if (icon) {
                icon.classList.remove("fa-eye-slash");
                icon.classList.add("fa-eye");
            }
        }
    };

    window.updateLen = function (val) {
        const charCount = document.getElementById("char-count");
        if (charCount) charCount.innerText = val;
    };

    window.generatePassword = function () {
        const lenEl = document.getElementById("pass-length");
        const length = lenEl ? parseInt(lenEl.value, 10) : 14;
        const useUpper = document.getElementById("inc-upper") ? document.getElementById("inc-upper").checked : true;
        const useSym = document.getElementById("inc-sym") ? document.getElementById("inc-sym").checked : true;

        const lower = "abcdefghijklmnopqrstuvwxyz";
        const upper = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
        const nums = "0123456789";
        const syms = "#@%&";

        let pool = lower + nums;
        let password = "";

        if (useUpper) {
            pool += upper;
            password += upper[Math.floor(Math.random() * upper.length)];
        }
        if (useSym) {
            pool += syms;
            password += syms[Math.floor(Math.random() * syms.length)];
        }
        password += lower[Math.floor(Math.random() * lower.length)];
        password += nums[Math.floor(Math.random() * nums.length)];

        while (password.length < length) {
            password += pool[Math.floor(Math.random() * pool.length)];
        }

        password = password.split("").sort(() => 0.5 - Math.random()).join("");

        const passOutput = document.getElementById("pass-output");
        if (passOutput) passOutput.innerText = password;

        const btnCopy = document.getElementById("btn-copy");
        if (btnCopy) {
            btnCopy.innerHTML = '<i class="fas fa-copy mr-1"></i> Copiar';
            btnCopy.style.color = "white";
        }

        return password;
    };

    window.copyPassword = function () {
        const passOutput = document.getElementById("pass-output");
        const txt = passOutput ? passOutput.innerText : "";
        if (!txt) return;

        navigator.clipboard.writeText(txt).then(() => {
            const btnCopy = document.getElementById("btn-copy");
            if (btnCopy) {
                btnCopy.innerHTML = '<i class="fas fa-check mr-1"></i> ¡Copiado!';
                btnCopy.style.color = "#0aff60";
            }
            window.avisar("Contraseña copiada al portapapeles", 'success');
        });
    };

    window.applyGeneratedPassword = function () {
        const passOutput = document.getElementById("pass-output");
        const txt = passOutput ? passOutput.innerText : "";
        if (!txt) return;

        if (passInput) passInput.value = txt;
        if (confirmInput) confirmInput.value = txt;

        validateRealTime();
        toggleGenerator();
        window.avisar("¡Contraseña segura aplicada a ambos campos!", 'success');
    };

    window.generateAndApplyDirect = function () {
        const pwd = generateStrongVaultPassword(16);
        if (passInput) passInput.value = pwd;
        if (confirmInput) confirmInput.value = pwd;

        validateRealTime();

        navigator.clipboard.writeText(pwd).then(() => {
            window.avisar("¡Contraseña generada, aplicada y copiada al portapapeles!", 'success');
        }).catch(() => {
            window.avisar("¡Contraseña segura aplicada a ambos campos!", 'success');
        });
    };

    function generateStrongVaultPassword(len = 16) {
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
        while (pwd.length < len) {
            pwd += all[Math.floor(Math.random() * all.length)];
        }
        return pwd.split("").sort(() => 0.5 - Math.random()).join("");
    }

    window.toggleGenerator = function () {
        const el = document.getElementById("draggable-gen");
        if (!el) return;
        const isHidden = el.style.display === "none" || el.style.display === "";
        el.style.display = isHidden ? "block" : "none";
        if (isHidden) {
            generatePassword();
        }
    };

    const dragEl = document.getElementById("draggable-gen");
    const dragHead = document.getElementById("drag-header");
    let pos1 = 0, pos2 = 0, pos3 = 0, pos4 = 0;

    if (dragHead && dragEl) {
        dragHead.onmousedown = function (e) {
            e.preventDefault();
            pos3 = e.clientX;
            pos4 = e.clientY;
            document.onmouseup = function () {
                document.onmouseup = null;
                document.onmousemove = null;
            };
            document.onmousemove = function (e) {
                e.preventDefault();
                pos1 = pos3 - e.clientX;
                pos2 = pos4 - e.clientY;
                pos3 = e.clientX;
                pos4 = e.clientY;
                dragEl.style.top = dragEl.offsetTop - pos2 + "px";
                dragEl.style.left = dragEl.offsetLeft - pos1 + "px";
                dragEl.style.transform = "none";
            };
        };
    }

    validateRealTime();
});
